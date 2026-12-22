# Public toilets in Berlin – supply and gaps

Streamlit app based on OpenStreetMap (OSM) data. It helps an intern at the Berlin Senate Department for
Mobility, Transport, Climate Protection and Environment (SenMVKU) to find postal code areas (PLZ) and
districts (Bezirk) that are poorly served by publicly accessible toilets, and to judge how reliable the
OSM data is for each gap.

**Live app:** https://softwareengineeringproject-group4xsu.streamlit.app/

Team: Xavier Darroman, Urmi Ahirekar, Shotaro Miyazaki (Advanced Software Engineering, group 4).

## Features
- Map of public toilets (OSM `amenity=toilets`): areas coloured by value, density heatmap or individual toilets
- Accessibility filter based on the OSM tag `access` (public only / public + unknown / all)
- Indicators per PLZ or district: number, per km², per 10,000 residents
- Ranking of the least served areas, with the share of toilets without `access` tag and an assessment
- Data quality report (missing tags, near-duplicates, points outside Berlin, postcode consistency)
- Chat assistant (LLM via API) that drafts briefing notes and assesses the reliability of gaps. It only
  receives the aggregated table and the quality report, not the raw OSM points.

## Project structure
```
main.py                  entry point of the Streamlit app
config.py                data sources, menus, parameters, LLM providers
download_osm.py          OSM download (run once, writes datasets/osm_*.csv)
core/                    existing application code (stays for now)
  methods.py             loading, spatial join, indicators, quality report, map, app
  chat.py                chat assistant
  HelperTools.py         helpers
osm_berlin/              NEW: one package per bounded context, split into layers
  data_acquisition/domain/
  geo_analysis/domain/   assessment.py (AssessmentRule), filters.py (filter_access)
  visualization/domain/
  chatbot_reporting/domain/
tests/                   NEW: mirrors osm_berlin/
  geo_analysis/domain/   test_assessment.py, test_filters.py
docs/                    NEW: Event Storming, context map, glossary, diagrams, priorities
datasets/                input data (OSM csv files, polygons, residents)
pytest.ini               lets pytest import the osm_berlin package
requirements.txt
```
The four bounded contexts come from our Event Storming (see `docs/`). Today only `geo_analysis` contains
code; the other `domain/` folders are prepared for the next steps. Later, each context gets `application/`
(use cases) and `infrastructure/` (download, files, map drawing) folders.

## Start the app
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

## Run the tests
```bash
pip install pytest
pytest
```
Run it in the project root. The tests cover the moved domain functions (`filter_access`, `AssessmentRule`).

## Data
| File | Content | Source |
|---|---|---|
| `datasets/osm_*.csv` | One point per OSM object (centroid), one file per source | OpenStreetMap via Overpass API (OSMnx) |
| `datasets/geodata_berlin_plz.csv`, `geodata_berlin_dis.csv` | PLZ and district polygons (WKT) | Course starter package |
| `datasets/plz_einwohner.csv` | Residents and area per PLZ | suche-postleitzahl.org |

The OSM data was downloaded once with `python download_osm.py` (date in `datasets/osm_download_info.json`).
The app never calls the Overpass API. To update the data: `python download_osm.py "Public toilets"`.

## Limits
OSM is crowd-sourced: completeness varies between areas, and about one third of the toilets have no
`access` tag. A low value is no proof of a lack of supply. Residents per district are approximated by
assigning each PLZ to the district of its centre. LLM answers must be checked against the data table.

## Use of generative AI
An LLM assistant (Claude) was used during development to draft code, tests, diagrams and documentation.
The team ran and reviewed the results. At runtime, the chat assistant calls an LLM through an API; its
answers are not deterministic and must be checked against the data table (see the documentation).

## Licence and attribution
Map data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).
