import pandas as pd
from osm_berlin.geo_analysis.domain.filters import filter_access

TOILETS = pd.DataFrame({
    "name": ["A", "B", "C", "D", "E"],
    "access": ["yes", "permissive", "customers", None, "private"],
})


def test_public_only_keeps_yes_and_permissive():
    result = filter_access(TOILETS, ["yes", "permissive"])
    assert list(result["name"]) == ["A", "B"]


def test_public_plus_unknown_keeps_untagged_toilets():
    result = filter_access(TOILETS, ["yes", "permissive", None])
    assert list(result["name"]) == ["A", "B", "D"]


def test_all_returns_every_toilet():
    assert len(filter_access(TOILETS, "all")) == 5
