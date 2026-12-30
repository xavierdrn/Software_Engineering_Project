import json
import os
# works locally and on Streamlit Community Cloud (no absolute path needed)
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import pandas                        as pd
import streamlit                     as st
from streamlit_folium                import st_folium

import core.chat                     as chat
import core.HelperTools              as ht
from config                          import pdict

# ---- composition root: the only place that knows domain, application AND adapters ----
from osm_berlin.geo_analysis.domain.filters import filter_access
from osm_berlin.geo_analysis.application.use_cases import CompareAreas, CompareRequest, UnknownAreaError
from osm_berlin.geo_analysis.infrastructure.area_repository import (
    GeoPandasAreaRepository, aggregate, assign_area, load_areas, residents_by_area)
from osm_berlin.geo_analysis.infrastructure.quality_report import quality_report
from osm_berlin.geo_analysis.infrastructure.ranking import least_served
from osm_berlin.data_acquisition.infrastructure.osm_loader import load_osm_points
from osm_berlin.data_acquisition.infrastructure.residents_loader import load_residents
from osm_berlin.visualization.infrastructure.map_builder import make_map

# Caching is a concern of the interface: the adapters stay plain functions
_load_areas = st.cache_data(load_areas)
_load_osm_points = st.cache_data(load_osm_points)


@st.cache_data(show_spinner="Loading data and assigning areas ...")
def prepare_source(label, pdict):
    """Loads one OSM source, assigns PLZ and Bezirk (spatial join) and runs the quality check"""
    cfg = pdict["sources"][label]
    plz = _load_areas(pdict["file_plz"], "PLZ")
    dis = _load_areas(pdict["file_dis"], "Bezirk")
    pts = _load_osm_points(cfg["file"])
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


# -----------------------------------------------------------------------------
@ht.timer
def main():
    """Main: Generation of Streamlit App for visualizing OpenStreetMap data in Berlin"""
    # residents per PLZ; the OSM data is loaded inside the app, depending on the pull-down menus
    df_residents = load_residents(pdict["file_residents"])
    make_streamlit_app(pdict, df_residents)


if __name__ == "__main__":
    main()
