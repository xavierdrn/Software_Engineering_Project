# Domain Model — ASE Part II Assignment
**Group 4** · Xavier Darroman, Urmi Ahirekar, Shotaro Miyazaki  
**Course:** Advanced Software Engineering · BHT Berlin · WS 2026/27  
**Deadline:** Sunday 13.12.2026, 23:55

---

## Step 1 — Event Storming, Context Map & Glossary

The Event Storming board and context map were created collaboratively in Miro (screenshot in the PDF submission).

**Bounded contexts identified from the timeline:**

| Context | Responsibility |
|---|---|
| **Data Acquisition** | OSM download, CSV loading, population data |
| **Geo Analysis** | Spatial join, accessibility filter, indicators, assessment |
| **Visualization** | Map display modes (choropleth, heatmap, markers), rankings |
| **Chatbot & Reporting** | LLM chat assistant, briefing note generation |

**Context map flow:** Data Acquisition → Geo Analysis → Visualization → Chatbot & Reporting

**Glossary:**

| # | Term | Definition |
|---|---|---|
| 1 | **Toilet** | OpenStreetMap object tagged `amenity=toilets` |
| 2 | **Area** | Geographic unit used to count toilets and calculate indicators (PLZ or Bezirk) |
| 3 | **Assessment** | Label given to a least-served area by a fixed rule (`AssessmentRule`) |
| 4 | **Access** | OSM tag `access` saying who may use a toilet (yes, permissive, customers, private) |
| 5 | **PLZ** | Postal-code area used for geographic analysis |
| 6 | **Bezirk** | Administrative district of Berlin |
| 7 | **Indicator** | A calculated measurement used to compare areas (count, per km², per 10 000 residents) |
| 8 | **Hotspot** | An unresolved question or risk in the project |

---

## Step 2 — User Stories

The three priorities highlighted in the use case diagram (marked in orange) form the user stories for this sprint.

### Priority 1 — Compare two Berlin districts

> **As an analyst**, I want to compare two Berlin districts side by side by their toilet density per 10 000 residents, so that I can quickly identify which district is more underserved and present the finding directly to city planners.

**Why:** The current app only ranks individual PLZ areas. A district-level comparison is easier to present to SenMVKU stakeholders who think in administrative units (Bezirke), not postal codes.

---

### Priority 2 — Generate chatbot answers using verified indicators

> **As an analyst**, I want the chatbot to base its briefing notes only on aggregated, verified indicator values — not on raw OSM points — so that every automatically generated statement is grounded in data that has passed the quality checks.

**Why:** The chatbot currently receives raw OSM data. Filtering to verified aggregates improves reliability and aligns with the DDD principle: business rules (what counts as "verified") belong in the domain layer, not in the LLM prompt.

---

### Priority 3 — Run automated tests for core functions

> **As a developer**, I want automated tests for the core filter and assessment functions, so that regressions are caught immediately when functions are moved from `core/` into the `osm_berlin/` bounded-context packages.

**Why:** The DDD restructure relocates functions from `core/methods.py` into `osm_berlin/geo_analysis/domain/`. Without tests, a move that silently changes behaviour could break the live Streamlit app.

---

## Step 3 — UML Diagrams

### Use Case Diagram
See `Use_case.pdf` — actors: **Analyst**, **Developer**; use cases include load data, filter access, select area, calculate indicators, view map, view ranking, ask chatbot, generate briefing note, compare districts (priority), verified chatbot answers (priority), run tests (priority).

### Sequence Diagram
See `Sequence_Diagram.pdf` — Priority 1 "Compare two Berlin districts": 12-step flow across Analyst → Streamlit App → Core methods → GeoDataFrames → Comparison View (planned).

### Class Diagram

The diagram shows the domain classes currently in `osm_berlin/` and the main entities from the ubiquitous language (marked as planned where not yet implemented as classes).

```mermaid
classDiagram
    class AssessmentRule {
        <<frozen dataclass>>
        +uncertain_min: float = 0.5
        +assess(count: int, share_no_access: float) str
    }

    class Area {
        <<entity — planned>>
        +key: str
        +residents: int
        +area_km2: float
        +count: int
        +share_no_access: float
    }

    class DataSource {
        <<entity — planned>>
        +name: str
        +osm_file: str
    }

    class Toilet {
        <<entity — planned>>
        +osm_id: int
        +lat: float
        +lon: float
        +access: str
    }

    AssessmentRule ..> Area : assess()
    DataSource "1" o-- "*" Toilet : contains
    Area "1" *-- "*" Toilet : aggregated from
```

**Notes:**
- `AssessmentRule` lives in `osm_berlin/geo_analysis/domain/assessment.py` and is a value object (frozen dataclass). It currently has 3 unit tests in `tests/geo_analysis/domain/test_assessment.py`.
- `filter_access()` in `osm_berlin/geo_analysis/domain/filters.py` is a domain function (not a class). It has 3 unit tests in `tests/geo_analysis/domain/test_filters.py`.
- `Area`, `DataSource`, and `Toilet` are entities from the ubiquitous language. They currently live as pandas/geopandas DataFrames in `core/methods.py` and will be migrated to domain classes in a future sprint.

---

## Step 4 — Repository Restructure

The `restructure` branch adds the `osm_berlin/` package with four bounded contexts, each with a `domain/` layer, plus a `tests/` tree mirroring the structure.

**New structure added in this branch:**
```
osm_berlin/
├── data_acquisition/domain/
├── geo_analysis/domain/
│   ├── assessment.py      ← AssessmentRule (frozen dataclass)
│   └── filters.py         ← filter_access()
├── visualization/domain/
└── chatbot_reporting/domain/

tests/geo_analysis/domain/
├── test_assessment.py     ← 3 tests for AssessmentRule
└── test_filters.py        ← 3 tests for filter_access

pytest.ini                 ← pythonpath = . (fixes ModuleNotFoundError)
```

`core/methods.py` already imports from `osm_berlin`:
```python
from osm_berlin.geo_analysis.domain.assessment import AssessmentRule
from osm_berlin.geo_analysis.domain.filters import filter_access
```

**Running tests:**
```bash
pip install pytest geopandas pandas
pytest
# → 6 passed
```

> **Security note:** Never write an API key into code or push it to GitHub. Use `.streamlit/secrets.toml` locally (listed in `.gitignore`) or environment variables in deployment.
