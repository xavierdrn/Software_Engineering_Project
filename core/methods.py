"""Intentionally (almost) empty.

The functions that used to live here moved into the bounded contexts:
  loading OSM / residents   -> osm_berlin/data_acquisition/infrastructure/
  areas, aggregate, ranking, quality report -> osm_berlin/geo_analysis/infrastructure/
  map                       -> osm_berlin/visualization/infrastructure/
  the Streamlit page and the wiring -> main.py (composition root)
"""
