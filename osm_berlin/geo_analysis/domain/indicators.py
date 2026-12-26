from abc import ABC, abstractmethod

from osm_berlin.geo_analysis.domain.area import Area

MIN_RESIDENTS = 500
PER_RESIDENTS = 10_000


class Indicator(ABC):
    """A measurement used to compare areas."""

    @abstractmethod
    def value(self, area: Area) -> float | None:
        """Float, or None if the value is not meaningful for this area."""


class Count(Indicator):
    def value(self, area: Area) -> float | None:
        return float(area.count)


class PerKm2(Indicator):
    def value(self, area: Area) -> float | None:
        if area.area_km2 <= 0:
            return None
        return area.count / area.area_km2


class PerTenThousandResidents(Indicator):
    """Areas with fewer than min_residents get no value (too few people for a fair rate)."""

    def __init__(self, min_residents: int = MIN_RESIDENTS):
        self.min_residents = min_residents

    def value(self, area: Area) -> float | None:
        if area.residents is None or area.residents < self.min_residents:
            return None
        return area.count / area.residents * PER_RESIDENTS