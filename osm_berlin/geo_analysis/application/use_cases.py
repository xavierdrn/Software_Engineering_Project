"""Use case: compare two areas by one indicator."""
from dataclasses import dataclass

from osm_berlin.geo_analysis.application.ports import AreaRepository
from osm_berlin.geo_analysis.domain.area import Area
from osm_berlin.geo_analysis.domain.comparison import Comparison, compare
from osm_berlin.geo_analysis.domain.indicators import Count, PerKm2, PerTenThousandResidents

# The names match p["indicators"] in config.py, so the UI can pass its menu value straight in.
INDICATORS = {
    "Number": Count(),
    "Number per km2": PerKm2(),
    "Number per 10,000 residents": PerTenThousandResidents(),
}


class UnknownAreaError(Exception):
    """There is no area with the requested key."""


@dataclass(frozen=True)
class CompareRequest:
    key_a: str
    key_b: str
    indicator_name: str


@dataclass(frozen=True)
class CompareResult:
    indicator_name: str
    comparison: Comparison


class CompareAreas:
    def __init__(self, repository: AreaRepository):
        self._repository = repository

    def execute(self, request: CompareRequest) -> CompareResult:
        indicator = INDICATORS[request.indicator_name]
        area_a = self._get(request.key_a)
        area_b = self._get(request.key_b)
        return CompareResult(request.indicator_name, compare(area_a, area_b, indicator))

    def _get(self, key: str) -> Area:
        try:
            return self._repository.get_area(key)
        except KeyError as error:
            raise UnknownAreaError(f"Unknown area: {key!r}") from error
