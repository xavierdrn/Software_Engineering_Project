"""Adapter of the geo_analysis context: GeoPandas implementation of the AreaRepository port.

All file access and all GeoPandas code of this context lives here. The domain only sees Area objects.
(Caching with @st.cache_data is the job of the interface, see core/methods.py.)
"""
import geopandas as gpd
import pandas as pd

from config import pdict as CFG
from osm_berlin.geo_analysis.domain.area import Area


def load_areas(file, key, folder="datasets/"):
    """Polygons (PLZ or Bezirk) from WKT csv -> GeoDataFrame (one row per area, EPSG:4326)"""
    df = pd.read_csv(folder + file, sep=";")
    gdf = gpd.GeoDataFrame(df[[key]], geometry=gpd.GeoSeries.from_wkt(df["geometry"]), crs=CFG["crs_geo"])
    gdf["geometry"] = gdf.geometry.make_valid()           # repairs self-intersections, if any
    return gdf.dissolve(by=key, as_index=False)[[key, "geometry"]]


def assign_area(gdf_points, gdf_areas, key):
    """Spatial join: adds column <key> (PLZ / Bezirk) to every point. NaN = outside of all areas.
    Points exactly on a border can match twice -> only the first match is kept."""
    pts = gdf_points.drop(columns=[key], errors="ignore")          # avoid key_left / key_right
    j = gpd.sjoin(pts, gdf_areas[[key, "geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated(keep="first")]
    return j.drop(columns=["index_right"], errors="ignore")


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


def area_table(gdf_points, gdf_areas, key, residents):
    """One row per area (also areas without objects = 0) with columns count, area_km2, Einwohner."""
    keys = gdf_points[key].dropna().astype(gdf_areas[key].dtype)      # NaN = outside Berlin
    counts = keys.value_counts().rename("count").rename_axis(key).reset_index()
    table = gdf_areas[[key, "geometry"]].merge(counts, on=key, how="left")
    table["count"] = table["count"].fillna(0).astype(int)
    table["area_km2"] = table.to_crs(CFG["crs_metric"]).geometry.area / 1e6
    return table.merge(residents[[key, "Einwohner"]], on=key, how="left")


class GeoPandasAreaRepository:
    """AreaRepository built from the area table (columns <key>, count, area_km2, Einwohner).

    Build it with the points that are currently shown (after the access filter), so that
    Area.count follows the selected filter and area unit.
    """

    def __init__(self, table, key):
        self._key = key
        records = pd.DataFrame(table.drop(columns="geometry", errors="ignore")).to_dict("records")
        areas = [self._to_area(record) for record in records]
        self._areas = {area.key: area for area in areas}

    def _to_area(self, record):
        residents = record.get("Einwohner")
        return Area(
            key=str(record[self._key]),                       # the domain uses text keys
            area_km2=float(record["area_km2"]),
            residents=None if pd.isna(residents) else int(residents),   # NaN is not None
            count=int(record["count"]),
        )

    def get_area(self, key: str) -> Area:
        return self._areas[key]                               # KeyError if unknown (see the port)

    def list_areas(self) -> list[Area]:
        return list(self._areas.values())
