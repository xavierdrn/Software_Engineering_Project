from osm_berlin.geo_analysis.domain.area import Area
from osm_berlin.geo_analysis.domain.comparison import compare
from osm_berlin.geo_analysis.domain.indicators import PerTenThousandResidents

MITTE = Area(key="Mitte", area_km2=40.0, residents=380_000, count=190)
SPANDAU = Area(key="Spandau", area_km2=92.0, residents=250_000, count=50)
TINY = Area(key="10117", area_km2=1.0, residents=300, count=2)


def test_compare_names_the_less_served_area():
    result = compare(MITTE, SPANDAU, PerTenThousandResidents())
    assert result.value_a == 5.0
    assert result.value_b == 2.0
    assert result.less_served == "Spandau"
    assert result.note is None


def test_compare_with_low_population_area_has_note_and_no_winner():
    result = compare(MITTE, TINY, PerTenThousandResidents())
    assert result.value_b is None
    assert result.note is not None
    assert result.less_served is None