from __future__ import annotations

from pathlib import Path

import pytest

from tests.fixtures.build_fixtures import build_variant_c_fixture


@pytest.fixture()
def fixture_parquet(tmp_path: Path) -> Path:
    return build_variant_c_fixture(tmp_path / "yellow_tripdata_fixture.parquet")


@pytest.fixture()
def fixture_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "fixtures_dir"
    build_variant_c_fixture(directory / "a_month.parquet")
    build_variant_c_fixture(directory / "b_month.parquet")
    return directory
