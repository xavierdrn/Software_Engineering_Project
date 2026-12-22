from dataclasses import dataclass

from osm_berlin.geo_analysis.domain.area import Area
from osm_berlin.geo_analysis.domain.indicators import Indicator

NO_VALUE_NOTE = "At least one area has too few residents or no area: no value."


@dataclass(frozen=True)
class Comparison:
    """Result of comparing two areas by one indicator."""
    area_a: str
    area_b: str
    value_a: float | None
    value_b: float | None
    note: str | None = None

    @property
    def less_served(self) -> str | None:
        """Key of the area with the lower value, None if not comparable or equal."""
        if self.value_a is None or self.value_b is None or self.value_a == self.value_b:
            return None
        return self.area_a if self.value_a < self.value_b else self.area_b


def compare(a: Area, b: Area, indicator: Indicator) -> Comparison:
    """Compare two areas side by side with the given indicator."""
    value_a, value_b = indicator.value(a), indicator.value(b)
    note = None
    if value_a is None or value_b is None:
        note = NO_VALUE_NOTE
    return Comparison(a.key, b.key, value_a, value_b, note)