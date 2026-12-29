"""Ports: what the application layer needs from the outside world."""
from typing import Protocol

from osm_berlin.geo_analysis.domain.area import Area


class AreaRepository(Protocol):
    def get_area(self, key: str) -> Area:
        """The area with this key. Raises KeyError if there is none."""
        ...

    def list_areas(self) -> list[Area]:
        """All areas."""
        ...
