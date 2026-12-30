import os
import json

import numpy                         as np
import pandas                        as pd
import geopandas                     as gpd
import streamlit                     as st
from streamlit_folium                import st_folium

import core.HelperTools              as ht
import core.chat                     as chat
from config                          import pdict as CFG      # only for CRS and thresholds
from osm_berlin.geo_analysis.domain.assessment import AssessmentRule
from osm_berlin.geo_analysis.domain.filters import filter_access
from osm_berlin.geo_analysis.domain.indicators import Count, PerKm2, PerTenThousandResidents
from osm_berlin.geo_analysis.application.use_cases import (CompareAreas, CompareRequest,
                                                           UnknownAreaError)
# adapters (infrastructure): the functions that moved there are re-exported for the existing app code
from osm_berlin.geo_analysis.infrastructure.area_repository import (
    GeoPandasAreaRepository, area_table, assign_area, residents_by_area)
from osm_berlin.geo_analysis.infrastructure.area_repository import load_areas as _load_areas
from osm_berlin.visualization.infrastructure.map_builder import make_map


# =============================================================================
# 1) Loading
# =============================================================================
load_areas = st.cache_data(_load_areas)       # caching is a concern of the interface, not of the adapter


@st.cache_data
def load_osm_points(file):
    """OSM csv (written by download_osm.py) -> GeoDataFrame of Points (EPSG:4326)"""
    df = pd.read_csv("datasets/" + file, sep=";", dtype={"addr:postcode": str}, low_memory=False)
    df = df.dropna(subset=["lat", "lon"]).reset_index(drop=True)
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs=CFG["crs_geo"])


@ht.timer
def preprop_resid(dfr):
    """Preprocessing plz_einwohner.csv: only PLZ and residents, only Berlin range"""
    d = dfr.loc[:, ["plz", "einwohner"]].rename(columns={"plz": "PLZ", "einwohner": "Einwohner"})
    return d[(d["PLZ"] > 10000) & (d["PLZ"] < 14200)].reset_index(drop=True)


# =============================================================================
# 3) Indicators
# =============================================================================
def _indicators():
    """The indicators of the domain; the 500-residents rule itself lives in domain/indicators.py"""
    return {"Number": Count(), "Number per km2": PerKm2(),
            "Number per 10,000 residents": PerTenThousandResidents(CFG["min_residents"])}


def aggregate(gdf_points, gdf_areas, key, indicator, residents):
    """One row per area (also areas without objects = 0) with columns count, area_km2, Einwohner, value.
    The counting is done by the adapter, the value by the domain indicator (None -> NaN = no value)."""
    agg = area_table(gdf_points, gdf_areas, key, residents)
    chosen = _indicators()[indicator]
    values = {area.key: chosen.value(area) for area in GeoPandasAreaRepository(agg, key).list_areas()}
    agg["value"] = agg[key].astype(str).map(values).astype(float)
    return agg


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


# =============================================================================
# 4) Data quality
# =============================================================================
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


# =============================================================================
# 5) Map
# =============================================================================
# =============================================================================
# 6) Streamlit app
# =============================================================================
@st.cache_data(show_spinner="Loading data and assigning areas ...")
def prepare_source(label, pdict):
    """Loads one OSM source, assigns PLZ and Bezirk (spatial join) and runs the quality check"""
    cfg = pdict["sources"][label]
    plz = load_areas(pdict["file_plz"], "PLZ")
    dis = load_areas(pdict["file_dis"], "Bezirk")
    pts = load_osm_points(cfg["file"])
    pts = assign_area(pts, plz, "PLZ")
    pts = assign_area(pts, dis, "Bezirk")
    return pts, plz, dis, quality_report(pts, plz, cfg["subcat"])


def _download_date(pdict, label):
    path = "datasets/" + pdict["file_info"]
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f).get(label, "unknown")
    return "unknown"


@ht.timer
def make_streamlit_app(pdict, df_residents):
    """Makes Streamlit App: OSM data of Berlin, controlled by pull-down menus"""
    st.set_page_config(page_title="OpenStreetMap Berlin", layout="wide")
    st.title("Public toilets in Berlin: supply and gaps")

    # ---- Data source: fixed to public toilets (Task 6.1, use case) ----------
    src = pdict["app_source"]
    cfg = pdict["sources"][src]
    if not os.path.exists("datasets/" + cfg["file"]):
        st.error("File datasets/" + cfg["file"] + " not found. Run:  python download_osm.py \"" + src + "\"")
        return
    pts, plz, dis, quality = prepare_source(src, pdict)

    # ---- Accessibility filter (Task 6.1) - replaces the generic category menu
    modes = list(pdict["access_modes"].keys())
    cat = st.sidebar.radio("Which toilets?", modes, index=modes.index(pdict["access_default"]),
                           help="OSM tag 'access'. About one third of the toilets have no access tag: "
                                "'Public only' underestimates the supply, 'All' overestimates it.")

    # ---- Other menus: plain labels and defaults that fit the use case -------
    area_names = list(pdict["areas"].keys())
    area_label = st.sidebar.selectbox("Compare by", area_names, index=area_names.index("District (Bezirk)"))
    ind   = st.sidebar.selectbox("Indicator", pdict["indicators"],
                                 index=pdict["indicators"].index("Number per 10,000 residents"),
                                 format_func=lambda x: pdict["indicator_labels"][x])
    mtype = st.sidebar.selectbox("Map", pdict["maptypes"], format_func=lambda x: pdict["maptype_labels"][x])

    key   = pdict["areas"][area_label]
    areas = plz if key == "PLZ" else dis
    pts_f = filter_access(pts, pdict["access_modes"][cat])
    if pts_f.empty:
        st.warning("No objects for this selection.")
        return
    residents = residents_by_area(df_residents, plz, dis, key)
    agg = aggregate(pts_f, areas, key, ind, residents)

    # Key figures
    c1, c2, c3 = st.columns(3)
    c1.metric("Objects shown", len(pts_f))
    c2.metric("Areas without any object", f"{(agg['count'] == 0).sum()} of {len(agg)}")
    if agg["value"].notna().any():
        low = agg.loc[agg["value"].idxmin()]
        c3.metric("Least served area", f"{low[key]}", f"{low['value']:.2f}", delta_color="off")

    # Map (Task 6.3: red = few toilets = gap)
    colors = pdict["gap_colors"]
    m = make_map(pts_f, agg, mtype, key=key, colors=colors, caption=pdict["indicator_labels"][ind])
    st_folium(m, width=1000, height=600, returned_objects=[])
    st.caption("© OpenStreetMap contributors (ODbL) - data downloaded on " + _download_date(pdict, src))

    # Task 6.3: ranking of the least served areas, always visible
    st.subheader("Least served areas - candidates for new public toilets")
    gaps = least_served(agg, pts_f, key, pdict["gap_top_n"][key], pdict["gap_uncertain_min"])
    st.dataframe(gaps.style.format({"value": "{:.2f}", "area_km2": "{:.1f}", "Einwohner": "{:,.0f}",
                                    "share_no_access": "{:.0%}"}, na_rep="-"),
                 use_container_width=True)
    st.caption("Rank 1 = lowest value of the selected indicator. Areas without value (fewer than "
               + str(pdict["min_residents"]) + " residents) are not ranked. 'share_no_access' = share of the "
               "shown toilets without OSM access tag. A low value is no proof of a lack of supply: "
               "OSM is less complete in outer districts.")

    # Priority 1: compare two areas. The use case computes it, the page only displays the result.
    st.subheader("Compare two areas")
    repo = GeoPandasAreaRepository(agg, key)
    keys = [area.key for area in repo.list_areas()]
    first_two = [str(k) for k in gaps[key].head(2)] + keys          # default: the two least served
    default_a, default_b = first_two[0], next((k for k in first_two[1:] if k != first_two[0]), first_two[0])
    col_a, col_b = st.columns(2)
    key_a = col_a.selectbox("Area A", keys, index=keys.index(default_a), key="cmp_a_" + key)
    key_b = col_b.selectbox("Area B", keys, index=keys.index(default_b), key="cmp_b_" + key)
    try:
        result = CompareAreas(repo).execute(CompareRequest(key_a, key_b, ind)).comparison
    except UnknownAreaError as error:
        st.error(str(error))
    else:
        label = pdict["indicator_labels"][ind]
        show = lambda v: "no value" if v is None else f"{v:.2f}"
        col_a.metric(f"{result.area_a} - {label}", show(result.value_a))
        col_b.metric(f"{result.area_b} - {label}", show(result.value_b))
        if result.less_served:
            st.write("Less served of the two: **" + result.less_served + "**")
        if result.note:
            st.info(result.note)

    # Table
    table = pd.DataFrame(agg.drop(columns="geometry")).sort_values("value", ascending=False)
    with st.expander("Top 3 areas and data table"):
        st.write(table.head(3))
        st.dataframe(table, use_container_width=True)
        st.download_button("Download CSV", table.to_csv(index=False, sep=";").encode("utf-8"),
                           file_name=f"{src}_{key}.csv", mime="text/csv")

    # Data quality
    with st.expander("Data quality"):
        st.dataframe(quality, use_container_width=True, hide_index=True)

    # ---- Chat assistant (LLM) - provided, see core/chat.py -------------------
    # Needs the variables src, cat, area_label, ind, mtype, key, pts_f, agg, quality from your code above.
    ctx = chat.build_context(src, cat, area_label, ind, mtype, key, pts_f, agg, quality)
    chat.render_chat(ctx, pdict)
