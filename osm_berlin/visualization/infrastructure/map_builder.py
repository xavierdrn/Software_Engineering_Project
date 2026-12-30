"""Adapter of the visualization context: draws the Folium map."""
import folium
import pandas as pd
from branca.colormap import LinearColormap
from folium.plugins import HeatMap, MarkerCluster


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
