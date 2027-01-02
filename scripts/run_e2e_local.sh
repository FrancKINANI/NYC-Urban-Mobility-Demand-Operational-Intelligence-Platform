#!/usr/bin/env bash
# Exécution E2E locale reproductible sur fixture éphémère (Mission 014.1, Lot 5).
#
# - base MongoDB éphémère nyc_mobility_e2e_local_<uuid> créée puis supprimée ;
# - préfixe Redis unique supprimé par SCAN/DEL ciblé (jamais FLUSHDB) ;
# - ports loopback dédiés (par défaut 18080 / 15173) pour éviter toute collision ;
# - aucune lecture ni écriture de la base nyc_mobility ;
# - la preuve (captures + JSON de vérification) est écrite sous
#   reports/evidence/mission014-1/e2e-local par défaut.
#
# Usage :
#   scripts/run_e2e_local.sh [--evidence-dir DIR]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

EVIDENCE_DIR="${EVIDENCE_DIR:-$ROOT/reports/evidence/mission014-1/e2e-local}"
if [[ "${1:-}" == "--evidence-dir" ]]; then
  EVIDENCE_DIR="$2"
  shift 2
fi

PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
API_PORT="${API_PORT:-18080}"
FRONTEND_PORT="${FRONTEND_PORT:-15173}"
SUFFIX="$(date +%s)-$$"
DB="nyc_mobility_e2e_local_${SUFFIX}"
PREFIX="nyc-mob-e2e-local-${SUFFIX}"
DATASET_VERSION="${NYC_DATASET_VERSION:-yellow_2025_v001}"
API_URL="http://127.0.0.1:${API_PORT}"
FRONTEND_URL="http://127.0.0.1:${FRONTEND_PORT}"

export NYC_MONGODB_DB="$DB"
export NYC_MONGODB_URI="${NYC_MONGODB_URI:-mongodb://127.0.0.1:27017}"
export NYC_REDIS_URL="${NYC_REDIS_URL:-redis://127.0.0.1:6379/0}"
export NYC_REDIS_KEY_PREFIX="$PREFIX"
export NYC_DATASET_VERSION="$DATASET_VERSION"
export NYC_API_CORS_ORIGINS="${FRONTEND_URL},http://localhost:${FRONTEND_PORT}"

mkdir -p "$EVIDENCE_DIR"
EVIDENCE_DIR="$(cd "$EVIDENCE_DIR" && pwd)"
SEED_FLAGS=()
if [[ "${E2E_EXTRA_FORECAST_MODEL:-0}" == "1" ]]; then
  SEED_FLAGS+=(--extra-forecast-model)
fi
"$PYTHON" scripts/seed_e2e_fixture.py --db "$DB" --dataset-version "$DATASET_VERSION" "${SEED_FLAGS[@]}" >/dev/null

API_PID=""
VITE_PID=""
cleanup() {
  set +e
  if [[ -n "$API_PID" ]]; then
    kill "$API_PID" 2>/dev/null || true
  fi
  if [[ -n "$VITE_PID" ]]; then
    kill "$VITE_PID" 2>/dev/null || true
  fi
  wait 2>/dev/null
  "$PYTHON" scripts/seed_e2e_fixture.py --db "$DB" --drop >/dev/null 2>&1
  "$PYTHON" - "$PREFIX" <<'PY' >/dev/null 2>&1
import sys
import redis

client = redis.Redis.from_url(
    "redis://127.0.0.1:6379/0",
    decode_responses=True,
    socket_connect_timeout=1,
    socket_timeout=1,
)
keys = list(client.scan_iter(match=f"{sys.argv[1]}:*"))
if keys:
    client.delete(*keys)
client.close()
PY
}
trap cleanup EXIT

"$PYTHON" -m uvicorn src.api.app:app --host 127.0.0.1 --port "$API_PORT" \
  >"$EVIDENCE_DIR/api.log" 2>&1 &
API_PID=$!

(
  cd frontend
  exec env VITE_API_BASE_URL="$API_URL" ./node_modules/.bin/vite \
    --host 127.0.0.1 --port "$FRONTEND_PORT" --strictPort \
    >"$EVIDENCE_DIR/frontend.log" 2>&1
) &
VITE_PID=$!

for _ in $(seq 1 80); do
  if curl -sf "$API_URL/health" >/dev/null 2>&1; then break; fi
  sleep 0.25
done
if ! curl -sf "$API_URL/health" >/dev/null 2>&1; then
  echo "API non prête sur $API_URL" >&2
  tail -40 "$EVIDENCE_DIR/api.log" >&2 || true
  exit 1
fi
for _ in $(seq 1 80); do
  if curl -sf "$FRONTEND_URL" >/dev/null 2>&1; then break; fi
  sleep 0.25
done
if ! curl -sf "$FRONTEND_URL" >/dev/null 2>&1; then
  echo "Frontend non prêt sur $FRONTEND_URL" >&2
  tail -40 "$EVIDENCE_DIR/frontend.log" >&2 || true
  exit 1
fi

set +e
(
  cd frontend
  EVIDENCE_DIR="$EVIDENCE_DIR" \
  FRONTEND_URL="$FRONTEND_URL" \
  VITE_API_BASE_URL="$API_URL" \
  EXPECTED_FORECAST_MODEL_VERSION="${EXPECTED_FORECAST_MODEL_VERSION:-seasonal_blend_v1}" \
  npm run test:real
)
RC=$?
set -e

"$PYTHON" - "$EVIDENCE_DIR/real-backend-verification.json" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
if not path.exists():
    print("Rapport E2E introuvable", file=sys.stderr)
    raise SystemExit(2)
report = json.loads(path.read_text(encoding="utf-8"))
failed = [item["check"] for item in report.get("results", []) if not item.get("passed")]
print(json.dumps({
    "report": str(path),
    "passed": report.get("passed"),
    "checks_total": len(report.get("results", [])),
    "failed": failed,
}, indent=2, ensure_ascii=False))
raise SystemExit(0 if report.get("passed") and not failed else 1)
PY
exit $RC
