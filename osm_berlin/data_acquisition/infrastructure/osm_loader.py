"""Adapter of the data_acquisition context: reads the OSM csv written by download_osm.py."""
import geopandas as gpd
import pandas as pd

from config import pdict as CFG


def load_osm_points(file, folder="datasets/"):
    """OSM csv (written by download_osm.py) -> GeoDataFrame of Points (EPSG:4326)"""
    df = pd.read_csv(folder + file, sep=";", dtype={"addr:postcode": str}, low_memory=False)
    df = df.dropna(subset=["lat", "lon"]).reset_index(drop=True)
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs=CFG["crs_geo"])
