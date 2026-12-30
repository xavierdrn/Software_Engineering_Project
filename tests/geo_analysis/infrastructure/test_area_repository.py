"""Integration test of the GeoPandas adapter with a tiny fixture (tests/data/, 3 areas, 10 points)."""
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest

from osm_berlin.geo_analysis.application.use_cases import CompareAreas, CompareRequest, UnknownAreaError
from osm_berlin.geo_analysis.domain.indicators import PerTenThousandResidents
from osm_berlin.geo_analysis.infrastructure.area_repository import (
    GeoPandasAreaRepository, area_table, assign_area, load_areas)

DATA = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture
def repository():
    areas = load_areas("mini_areas.csv", "PLZ", folder=str(DATA) + "/")
    df = pd.read_csv(DATA / "mini_points.csv", sep=";")
    points = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs="EPSG:4326")
    points = assign_area(points, areas, "PLZ")
    residents = pd.read_csv(DATA / "mini_residents.csv")
    return GeoPandasAreaRepository(area_table(points, areas, "PLZ", residents), "PLZ")


def test_counts_points_per_area_and_ignores_points_outside(repository):
    counts = {area.key: area.count for area in repository.list_areas()}
    assert counts == {"10115": 4, "10117": 3, "10119": 2}      # the point in Munich is not counted


def test_area_without_residents_data_has_none_not_nan(repository):
    assert repository.get_area("10119").residents is None


def test_area_has_a_positive_surface_in_km2(repository):
    assert 0.5 < repository.get_area("10115").area_km2 < 1.5


def test_unknown_area_raises_key_error(repository):
    with pytest.raises(KeyError):
        repository.get_area("99999")


def test_compare_areas_use_case_with_the_real_adapter(repository):
    result = CompareAreas(repository).execute(CompareRequest("10115", "10117", "Number")).comparison
    assert (result.value_a, result.value_b) == (4.0, 3.0)
    assert result.less_served == "10117"


def test_small_area_has_no_value_per_residents_and_comparison_explains_it(repository):
    assert PerTenThousandResidents().value(repository.get_area("10117")) is None    # 300 residents
    result = CompareAreas(repository).execute(
        CompareRequest("10115", "10117", "Number per 10,000 residents")).comparison
    assert result.value_b is None and result.note is not None


def test_use_case_raises_named_error_for_unknown_area(repository):
    with pytest.raises(UnknownAreaError):
        CompareAreas(repository).execute(CompareRequest("10115", "99999", "Number"))
