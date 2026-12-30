"""Automatic data quality checks of one OSM file."""
import numpy as np
import pandas as pd

from config import pdict as CFG


def quality_report(gdf_points, gdf_areas, subcat=None):
    """Automatic checks of one OSM file. Expects column 'PLZ' (from assign_area). Returns DataFrame."""
    # TODO (see Task 5): number of objects, share without name, share without <subcat>,
    #      near-duplicates (same name, closer than CFG["dup_distance_m"] metres - compute in CFG["crs_metric"]),
    #      points outside Berlin (PLZ is NaN), implausible coordinates (CFG["berlin_lat"], CFG["berlin_lon"]),
    #      share of objects with addr:postcode and how often it equals the PLZ of the spatial join,
    #      number of PLZ areas without any object.
    #      Return a DataFrame with the columns "Check" and "Result".
    n = len(gdf_points)
    pct = lambda k: f"{k} ({k / n:.1%})" if n else "0"
    rows = [("Number of objects", str(n))]

    # Missing name / missing sub-category
    no_name = gdf_points["name"].isna().sum() if "name" in gdf_points else n
    rows.append(("Without name", pct(no_name)))
    if subcat:
        no_sub = gdf_points[subcat].isna().sum() if subcat in gdf_points else n
        rows.append((f"Without '{subcat}'", pct(no_sub)))

    # Near-duplicates: same name AND closer than CFG["dup_distance_m"] metres (computed in metres)
    named = gdf_points.dropna(subset=["name"]).to_crs(CFG["crs_metric"]) if "name" in gdf_points else gdf_points.iloc[0:0]
    dup_idx = set()
    for _, g in named.groupby("name"):
        if len(g) < 2:
            continue
        xy = np.column_stack([g.geometry.x, g.geometry.y])
        d = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(axis=2))
        np.fill_diagonal(d, np.inf)
        dup_idx.update(g.index[(d < CFG["dup_distance_m"]).any(axis=1)])
    rows.append((f"Near-duplicates (same name, < {CFG['dup_distance_m']} m)", pct(len(dup_idx))))

    # Outside Berlin / implausible coordinates
    rows.append(("Outside all PLZ areas (outside Berlin)", pct(gdf_points["PLZ"].isna().sum())))
    lat_ok = gdf_points["lat"].between(*CFG["berlin_lat"])
    lon_ok = gdf_points["lon"].between(*CFG["berlin_lon"])
    rows.append(("Implausible coordinates (outside lat/lon box)", pct((~(lat_ok & lon_ok)).sum())))

    # addr:postcode vs. spatial join
    if "addr:postcode" in gdf_points:
        pc = gdf_points["addr:postcode"].astype("string").str.strip()
        has = pc.notna() & (pc != "")
        joined = gdf_points["PLZ"].dropna().astype(int).astype(str).str.zfill(5).reindex(gdf_points.index)
        same = (pc[has] == joined[has]).sum()
        rows.append(("With addr:postcode", pct(has.sum())))
        rows.append(("addr:postcode = PLZ of spatial join",
                     f"{same} of {has.sum()} ({same / has.sum():.1%})" if has.sum() else "no addr:postcode"))

    # Areas without any object
    empty = (~gdf_areas["PLZ"].isin(gdf_points["PLZ"].dropna())).sum()
    rows.append(("PLZ areas without any object", f"{empty} of {len(gdf_areas)}"))

    return pd.DataFrame(rows, columns=["Check", "Result"])
