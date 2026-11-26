# Public toilets in Berlin – supply and gaps

Streamlit app based on OpenStreetMap (OSM) data. It helps an intern at the Berlin Senate Department for
Mobility, Transport, Climate Protection and Environment (SenMVKU) to find postal code areas and districts
that are poorly served by publicly accessible toilets, and to judge how reliable the OSM data is for each gap.

**Live app:** <link to the Streamlit Community Cloud app>

## Features
- Map of public toilets (OSM `amenity=toilets`): areas coloured by value, density heatmap or individual toilets
- Accessibility filter based on the OSM tag `access` (public only / public + unknown / all)
- Indicators per postal code (PLZ) or district (Bezirk): number, per km², per 10,000 residents
- Ranking of the least served areas, with the share of toilets without `access` tag and an assessment
- Data quality report (missing tags, near-duplicates, points outside Berlin, postcode consistency)
- Chat assistant (LLM via API) that drafts briefing notes and assesses the reliability of gaps.
  It only receives the aggregated table and the quality report, not the raw OSM points.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run main.py
```
For the chat assistant, create `.streamlit/secrets.toml` (never commit it):
```toml
OPENAI_API_KEY = "sk-..."
```
The key can also be entered in the sidebar. Other providers (Mistral, DeepSeek, Anthropic, local Ollama)
are defined in `config.py`.

## Data
| File | Content | Source |
|---|---|---|
| `datasets/osm_*.csv` | One point per OSM object (centroid), one file per source | OpenStreetMap via Overpass API (OSMnx) |
| `datasets/geodata_berlin_plz.csv`, `geodata_berlin_dis.csv` | PLZ and district polygons (WKT) | Course starter package |
| `datasets/plz_einwohner.csv` | Residents and area per PLZ | suche-postleitzahl.org |

The OSM data was downloaded once with `python download_osm.py` (date in `datasets/osm_download_info.json`).
The app never calls the Overpass API. To update the data: `python download_osm.py "Public toilets"`.

## Project structure
```
main.py              entry point
config.py            data sources, menus, parameters, LLM providers
download_osm.py      OSM download (run once)
core/methods.py      loading, spatial join, indicators, quality report, map, Streamlit app
core/chat.py         chat assistant
core/HelperTools.py  helpers
datasets/            input data
```

## Limits
OSM is crowd-sourced: completeness varies between areas, and about one third of the toilets have no
`access` tag. A low value is no proof of a lack of supply. Residents per district are approximated by
assigning each PLZ to the district of its centre. LLM answers must be checked against the data table.

## Licence and attribution
Map data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).

## Streamlit App URL
https://softwareengineeringproject-group4xsu.streamlit.app/
