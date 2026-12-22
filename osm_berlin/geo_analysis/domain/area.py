from dataclasses import dataclass


@dataclass
class Area:
    """A Berlin area (PLZ or Bezirk). Identity = key."""
    key: str
    area_km2: float
    residents: int | None = None
    count: int = 0