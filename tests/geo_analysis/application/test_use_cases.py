import pytest

from osm_berlin.geo_analysis.application.use_cases import (
    CompareAreas,
    CompareRequest,
    UnknownAreaError,
)
from tests.geo_analysis.application.fake_repository import FakeAreaRepository

PER_RESIDENTS = "Number per 10,000 residents"


@pytest.fixture
def compare_areas():
    return CompareAreas(FakeAreaRepository())


def test_compares_two_areas(compare_areas):
    result = compare_areas.execute(CompareRequest("Mitte", "Spandau", PER_RESIDENTS))

    assert result.comparison.value_a == 5.0
    assert result.comparison.value_b == 2.0
    assert result.comparison.less_served == "Spandau"
    assert result.comparison.note is None


def test_unknown_area_raises_named_error(compare_areas):
    with pytest.raises(UnknownAreaError, match="Atlantis"):
        compare_areas.execute(CompareRequest("Mitte", "Atlantis", PER_RESIDENTS))


def test_area_under_500_residents_has_no_value_but_a_note(compare_areas):
    result = compare_areas.execute(CompareRequest("Mitte", "14053", PER_RESIDENTS))

    assert result.comparison.value_b is None
    assert result.comparison.note is not None
    assert result.comparison.less_served is None
