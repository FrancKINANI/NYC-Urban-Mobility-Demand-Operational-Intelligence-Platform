from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core.config import Settings

ALLOWED_ORIGIN = "http://127.0.0.1:5173"


def make_client(settings: Settings | None = None) -> TestClient:
    # URI volontairement injoignable : ces tests unitaires ne doivent dépendre
    # d'aucun MongoDB local (la CI n'en fournit pas).
    return TestClient(
        create_app(
            settings
            or Settings(
                mongo_uri="mongodb://127.0.0.1:1",
                mongodb_db="nyc_mobility_unit_test",
                mongo_timeout_ms=50,
            )
        )
    )


def test_validation_errors_are_structured_400_without_internal_details() -> None:
    with make_client() as client:
        cases = [
            "/api/v1/analytics/overview",
            "/api/v1/analytics/overview?from=2025-01-02&to=2025-01-01",
            "/api/v1/analytics/overview?from=2025-01-01&to=2025-02-15",
            "/api/v1/analytics/overview?from=2025-1-1&to=2025-01-02",
            "/api/v1/analytics/demand?from=2025-01-01&to=2025-01-02&granularity=minute",
            "/api/v1/analytics/demand?from=2025-01-01&to=2025-01-02&zone_id=266",
            "/api/v1/analytics/od-flows?from=2025-01-01&to=2025-01-02&limit=501",
            "/api/v1/analytics/od-flows?from=2025-01-01&to=2025-01-02&page=0",
            "/api/v1/meta/runs?limit=101",
        ]
        for url in cases:
            response = client.get(url)
            assert response.status_code == 400, (url, response.text)
            body = response.json()
            assert set(body) == {"error"}
            assert set(body["error"]) == {"code", "message", "details"}
            assert body["error"]["code"] == "INVALID_PARAMETER"
            assert "Traceback" not in response.text
            assert "mongodb://" not in response.text


def test_invalid_borough_returns_structured_400_with_reference(monkeypatch) -> None:
    app = create_app(
        Settings(
            mongo_uri="mongodb://127.0.0.1:1",
            mongodb_db="nyc_mobility_unit_test",
            mongo_timeout_ms=50,
        )
    )
    with TestClient(app) as client:
        monkeypatch.setattr(
            app.state.analytics_service,
            "_zones_reference",
            lambda: ([], set(), {"manhattan": "Manhattan"}),
        )
        response = client.get(
            "/api/v1/analytics/demand?from=2025-01-01&to=2025-01-02&borough=Boston"
        )
        assert response.status_code == 400, response.text
        body = response.json()
        assert set(body) == {"error"}
        assert body["error"]["code"] == "INVALID_PARAMETER"
        assert body["error"]["details"]["field"] == "borough"
        assert body["error"]["details"]["reason"] == "not_in_reference"
        assert "Traceback" not in response.text
        assert "mongodb://" not in response.text


def test_unknown_route_and_write_method_are_structured_errors() -> None:
    with make_client() as client:
        not_found = client.get("/api/v1/unknown")
        assert not_found.status_code == 404
        assert not_found.json()["error"]["code"] == "NOT_FOUND"

        forecast_invalid = client.get(
            "/api/v1/analytics/forecast?from=2025-01-01&to=2025-01-02"
            "&model_version=bad%20version"
        )
        assert forecast_invalid.status_code == 400
        assert forecast_invalid.json()["error"]["code"] == "INVALID_PARAMETER"

        forecast_unreachable = client.get(
            "/api/v1/analytics/forecast?from=2025-01-01&to=2025-01-02"
        )
        assert forecast_unreachable.status_code == 503
        assert forecast_unreachable.json()["error"]["code"] == "MONGODB_UNAVAILABLE"

        write = client.post("/api/v1/zones", json={})
        assert write.status_code == 405
        assert write.json()["error"]["code"] == "METHOD_NOT_ALLOWED"

        delete = client.delete("/api/v1/analytics/overview?from=2025-01-01&to=2025-01-02")
        assert delete.status_code == 405
        assert delete.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_only_read_only_api_routes_exist() -> None:
    app = create_app(Settings())
    paths = app.openapi()["paths"]
    assert set(paths) == {
        "/health",
        "/api/v1/meta/runs",
        "/api/v1/zones",
        "/api/v1/analytics/overview",
        "/api/v1/analytics/demand",
        "/api/v1/analytics/performance",
        "/api/v1/analytics/od-flows",
        "/api/v1/analytics/forecast",
    }
    for path, operations in paths.items():
        assert set(operations) == {"get"}
        lowered = path.lower()
        for forbidden in ("admin", "pipeline", "ingest", "publish", "write"):
            assert forbidden not in lowered


def test_mongodb_unavailable_returns_structured_503_for_health_and_analytics() -> None:
    settings = Settings(
        mongo_uri="mongodb://127.0.0.1:1",
        mongodb_db="nyc_mobility_unreachable_test",
        mongo_timeout_ms=100,
    )
    with TestClient(create_app(settings)) as client:
        for url in (
            "/health",
            "/api/v1/analytics/overview?from=2025-01-01&to=2025-01-02",
            "/api/v1/analytics/forecast?from=2025-01-01&to=2025-01-02",
            "/api/v1/meta/runs?limit=5",
        ):
            response = client.get(url)
            assert response.status_code == 503, (url, response.text)
            body = response.json()
            assert body["error"]["code"] == "MONGODB_UNAVAILABLE"
            assert body["error"]["details"] == {}
            assert "Traceback" not in response.text
            assert "127.0.0.1:1" not in response.text
            assert "pymongo" not in response.text.lower()


def test_cors_allows_only_configured_local_origins() -> None:
    with make_client() as client:
        allowed = client.get(
            "/api/v1/analytics/overview", headers={"Origin": ALLOWED_ORIGIN}
        )
        assert allowed.status_code == 400
        assert allowed.headers.get("access-control-allow-origin") == ALLOWED_ORIGIN

        disallowed = client.get(
            "/api/v1/analytics/overview",
            headers={"Origin": "http://evil.example"},
        )
        assert disallowed.status_code == 400
        assert "access-control-allow-origin" not in disallowed.headers
