import os
import json

import numpy                         as np
import pandas                        as pd
import geopandas                     as gpd
import folium
from folium.plugins                  import HeatMap, MarkerCluster
from branca.colormap                 import LinearColormap
import streamlit                     as st
from streamlit_folium                import st_folium

import core.HelperTools              as ht
import core.chat                     as chat
from config                          import pdict as CFG      # only for CRS and thresholds


# =============================================================================
# 1) Loading
# =============================================================================
@st.cache_data
def load_areas(file, key):
    """Polygons (PLZ or Bezirk) from WKT csv -> GeoDataFrame (one row per area, EPSG:4326)"""
    df = pd.read_csv("datasets/" + file, sep=";")
    gdf = gpd.GeoDataFrame(df[[key]], geometry=gpd.GeoSeries.from_wkt(df["geometry"]), crs=CFG["crs_geo"])
    gdf["geometry"] = gdf.geometry.make_valid()           # repairs self-intersections, if any
    return gdf.dissolve(by=key, as_index=False)[[key, "geometry"]]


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
# 2) Spatial join and category filter
# =============================================================================
def assign_area(gdf_points, gdf_areas, key):
    """Spatial join: adds column <key> (PLZ / Bezirk) to every point. NaN = outside of all areas.
    Points exactly on a border can match twice -> only the first match is kept."""
    pts = gdf_points.drop(columns=[key], errors="ignore")          # avoid key_left / key_right
    j = gpd.sjoin(pts, gdf_areas[[key, "geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated(keep="first")]
    return j.drop(columns=["index_right"], errors="ignore")


def _split_values(series):
    """'italian;pizza' -> ['italian', 'pizza'] (empty list if missing)"""
    return series.fillna("").astype(str).str.split(";").apply(lambda v: [x.strip() for x in v if x.strip()])


def category_options(gdf, col, n=10):
    """The n most frequent values of a (multi-valued) attribute, for the dependent menu"""
    if col is None or col not in gdf.columns:
        return []
    return _split_values(gdf[col]).explode().dropna().value_counts().head(n).index.tolist()


def filter_category(gdf, col, category):
    """Keeps objects that have <category> among their values (cuisine=italian;pizza counts for both)"""
    if category == "All" or col is None or col not in gdf.columns:
        return gdf
    return gdf[_split_values(gdf[col]).apply(lambda v: category in v)]


def filter_access(gdf, accepted):
    """Task 6.1: keeps toilets whose 'access' value is in <accepted> ("all" = no filter).
    None in <accepted> keeps the objects without access tag."""
    if accepted == "all" or "access" not in gdf.columns:
        return gdf
    acc = gdf["access"].astype("string").str.strip().str.lower()
    keep = acc.isin([v for v in accepted if v is not None])
    if None in accepted:
        keep = keep | acc.isna() | (acc == "")
    return gdf[keep.fillna(False)]


# =============================================================================
# 3) Indicators
# =============================================================================
def residents_by_area(df_res, gdf_plz, gdf_dis, key):
    """Residents per PLZ or per Bezirk (columns <key>, Einwohner)."""
    res = gdf_plz[["PLZ", "geometry"]].merge(df_res, on="PLZ", how="left")
    if key == "PLZ":
        return pd.DataFrame(res[["PLZ", "Einwohner"]])
    # APPROXIMATION: a PLZ that crosses a district border is counted entirely in the district that
    # contains (or is nearest to) its centre. Residents are not split by area share.
    cen = res.to_crs(CFG["crs_metric"])
    cen["geometry"] = cen.geometry.centroid
    dis = gdf_dis[["Bezirk", "geometry"]].to_crs(CFG["crs_metric"])
    j = gpd.sjoin_nearest(cen, dis, how="left")
    j = j[~j.index.duplicated(keep="first")]
    return j.groupby("Bezirk", as_index=False)["Einwohner"].sum(min_count=1)


def aggregate(gdf_points, gdf_areas, key, indicator, residents):
    """One row per area (also areas without objects = 0) with columns count, area_km2, Einwohner, value"""
    keys = gdf_points[key].dropna().astype(gdf_areas[key].dtype)      # NaN = outside Berlin
    counts = keys.value_counts().rename("count").rename_axis(key).reset_index()
    agg = gdf_areas[[key, "geometry"]].merge(counts, on=key, how="left")
    agg["count"] = agg["count"].fillna(0).astype(int)
    agg["area_km2"] = agg.to_crs(CFG["crs_metric"]).geometry.area / 1e6
    agg = agg.merge(residents[[key, "Einwohner"]], on=key, how="left")
    if indicator == "Number":
        agg["value"] = agg["count"].astype(float)
    elif indicator == "Number per km2":
        agg["value"] = agg["count"] / agg["area_km2"]
    else:   # "Number per 10,000 residents"
        ok = agg["Einwohner"] >= CFG["min_residents"]               # NaN residents -> False
        agg["value"] = np.where(ok, agg["count"] / agg["Einwohner"] * 10000, np.nan)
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

    def flag(r):
        if r["count"] == 0:
            return "No toilet mapped - check on site"
        if r["share_no_access"] >= uncertain_min:
            return "Uncertain - many toilets without access tag"
        return "Probably a real gap"

    t["Assessment"] = t.apply(flag, axis=1)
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
def make_map(gdf_points, gdf_agg, maptype, key="PLZ", colors=("yellow", "red"), caption="Value"):
    """Folium map: choropleth (areas), heatmap or marker clusters (single points)"""
    m = folium.Map(location=[52.52, 13.40], zoom_start=10, tiles="OpenStreetMap")

    if maptype == "Choropleth":
        vals = gdf_agg["value"].dropna()
        vmin, vmax = (float(vals.min()), float(vals.max())) if len(vals) else (0.0, 1.0)
        if vmax == vmin:
            vmax = vmin + 1
        cmap = LinearColormap(list(colors), vmin=vmin, vmax=vmax, caption=caption)
        g = gdf_agg[[key, "count", "value", "geometry"]].copy()
        g["value_txt"] = g["value"].map(lambda v: "no value" if pd.isna(v) else f"{v:.2f}")

        def style(feature):
            v = feature["properties"]["value"]
            return {"fillColor": "lightgrey" if v is None else cmap(v),
                    "color": "black", "weight": 0.5, "fillOpacity": 0.7}

        folium.GeoJson(g.to_json(), style_function=style,
                       tooltip=folium.GeoJsonTooltip(fields=[key, "count", "value_txt"],
                                                     aliases=[key, "Objects", caption])).add_to(m)
        cmap.add_to(m)
    elif maptype == "Heatmap":
        HeatMap(gdf_points[["lat", "lon"]].values.tolist(), radius=12).add_to(m)
    else:   # Point map (clusters)
        mc = MarkerCluster().add_to(m)
        for lat, lon, name in zip(gdf_points["lat"], gdf_points["lon"], gdf_points["name"]):
            folium.Marker([lat, lon], tooltip=name if pd.notna(name) else "(no name)").add_to(mc)
    return m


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
