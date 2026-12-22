import pandas as pd
from osm_berlin.geo_analysis.domain.filters import category_options, filter_category

TOILETS = pd.DataFrame({
    "name": ["A", "B", "C"],
    "fee": ["yes", "no;donation", None],
})


def test_filter_category_matches_one_of_several_values():
    result = filter_category(TOILETS, "fee", "donation")
    assert list(result["name"]) == ["B"]


def test_filter_category_all_keeps_everything():
    assert len(filter_category(TOILETS, "fee", "All")) == 3


def test_category_options_ignores_missing_values():
    assert sorted(category_options(TOILETS, "fee")) == ["donation", "no", "yes"]