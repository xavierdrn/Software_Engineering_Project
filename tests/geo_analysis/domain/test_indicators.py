from osm_berlin.geo_analysis.domain.area import Area
from osm_berlin.geo_analysis.domain.indicators import Count, PerKm2, PerTenThousandResidents

MITTE = Area(key="Mitte", area_km2=40.0, residents=380_000, count=190)


def test_count_returns_number_of_toilets():
    assert Count().value(MITTE) == 190.0


def test_per_km2_divides_by_area():
    assert PerKm2().value(MITTE) == 4.75


def test_per_km2_is_none_for_zero_area():
    empty = Area(key="X", area_km2=0.0, residents=1000, count=3)
    assert PerKm2().value(empty) is None


def test_per_10k_residents():
    assert PerTenThousandResidents().value(MITTE) == 5.0


def test_per_10k_is_none_below_500_residents():
    small = Area(key="10117", area_km2=1.0, residents=499, count=4)
    assert PerTenThousandResidents().value(small) is None


def test_per_10k_is_none_without_resident_data():
    unknown = Area(key="10999", area_km2=1.0, residents=None, count=4)
    assert PerTenThousandResidents().value(unknown) is None