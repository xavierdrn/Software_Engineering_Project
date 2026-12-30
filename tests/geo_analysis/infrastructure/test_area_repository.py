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


def _fixture_tables():
    areas = load_areas("mini_areas.csv", "PLZ", folder=str(DATA) + "/")
    df = pd.read_csv(DATA / "mini_points.csv", sep=";")
    points = assign_area(gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs="EPSG:4326"),
                         areas, "PLZ")
    return points, areas, pd.read_csv(DATA / "mini_residents.csv")


def test_aggregate_uses_the_domain_rule_for_small_areas():
    from osm_berlin.geo_analysis.infrastructure.area_repository import aggregate
    points, areas, residents = _fixture_tables()
    agg = aggregate(points, areas, "PLZ", "Number per 10,000 residents", residents)
    by_plz = agg.set_index("PLZ")["value"]
    assert by_plz[10115] == pytest.approx(4 / 20000 * 10000)      # 2.0
    assert pd.isna(by_plz[10117]) and pd.isna(by_plz[10119])      # 300 residents / no residents


def test_least_served_ranks_lowest_value_first_and_skips_areas_without_value():
    from osm_berlin.geo_analysis.infrastructure.area_repository import aggregate
    from osm_berlin.geo_analysis.infrastructure.ranking import least_served
    points, areas, residents = _fixture_tables()
    agg = aggregate(points, areas, "PLZ", "Number", residents)
    ranking = least_served(agg, points, "PLZ", 3, 0.5)
    assert list(ranking["PLZ"]) == [10119, 10117, 10115]          # 2, 3, 4 toilets
    assert ranking.index[0] == 1


def test_quality_report_counts_the_objects():
    from osm_berlin.geo_analysis.infrastructure.quality_report import quality_report
    points, areas, _ = _fixture_tables()
    report = quality_report(points, areas)
    assert dict(zip(report["Check"], report["Result"]))["Number of objects"] == "10"
