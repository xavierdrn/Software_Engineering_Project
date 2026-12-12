# osm_berlin/geo_analysis/domain/assessment.py
from dataclasses import dataclass

NO_TOILET = "No toilet mapped - check on site"
UNCERTAIN = "Uncertain - many toilets without access tag"
REAL_GAP = "Probably a real gap"


@dataclass(frozen=True)
class AssessmentRule:
    """Decides whether a low value is a probable real gap or a possible mapping gap."""
    uncertain_min: float = 0.5

    def assess(self, count: int, share_no_access: float) -> str:
        if count == 0:
            return NO_TOILET
        if share_no_access >= self.uncertain_min:
            return UNCERTAIN
        return REAL_GAP
