"""In-memory AreaRepository with hand-made areas (no files, no network)."""
from osm_berlin.geo_analysis.domain.area import Area


class FakeAreaRepository:
    def __init__(self):
        areas = [
            Area(key="Mitte", area_km2=40.0, residents=380_000, count=190),
            Area(key="Spandau", area_km2=92.0, residents=250_000, count=50),
            Area(key="Pankow", area_km2=103.0, residents=400_000, count=80),
            Area(key="14053", area_km2=2.0, residents=120, count=3),  # under 500 residents
        ]
        self._areas = {area.key: area for area in areas}

    def get_area(self, key: str) -> Area:
        return self._areas[key]

    def list_areas(self) -> list[Area]:
        return list(self._areas.values())
