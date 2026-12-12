from osm_berlin.geo_analysis.domain.assessment import AssessmentRule

def test_no_toilet_is_flagged():
    assert AssessmentRule().assess(0, float("nan")) == "No toilet mapped - check on site"

def test_many_untagged_toilets_is_uncertain():
    assert AssessmentRule(0.5).assess(4, 0.5) == "Uncertain - many toilets without access tag"

def test_few_untagged_toilets_is_real_gap():
    assert AssessmentRule(0.5).assess(4, 0.2) == "Probably a real gap"
