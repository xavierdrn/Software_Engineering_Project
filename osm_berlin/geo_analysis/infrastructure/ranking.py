"""Ranking of the least served areas (Task 6.3), as a table for the page."""
import numpy as np
import pandas as pd

from osm_berlin.geo_analysis.domain.assessment import AssessmentRule


def least_served(agg, gdf_points, key, top_n, uncertain_min):
    """Task 6.3: ranking of the least served areas (lowest value first, areas without value excluded),
    with the share of shown toilets without access tag and a reliability flag."""
    t = pd.DataFrame(agg.drop(columns="geometry")).dropna(subset=["value"])
    if "access" in gdf_points.columns:
        acc = gdf_points["access"].astype("string").str.strip()
        share = (acc.isna() | (acc == "")).groupby(gdf_points[key]).mean()
        share.index = share.index.astype(t[key].dtype)
        t["share_no_access"] = t[key].map(share)
    else:
        t["share_no_access"] = np.nan

    rule = AssessmentRule(uncertain_min)
    t["Assessment"] = t.apply(lambda r: rule.assess(r["count"], r["share_no_access"]), axis=1)
    t = t.sort_values(["value", "count"]).head(top_n).reset_index(drop=True)
    t.index = t.index + 1                                    # rank 1 = least served
    return t[[key, "count", "Einwohner", "area_km2", "value", "share_no_access", "Assessment"]]
