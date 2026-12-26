# Layer map (Exercise Sheet 2, Step 1)

| Function / module | Target file | Split needed? |
|---|---|---|
| load_areas | geo_analysis/infrastructure/area_repository.py | yes, @st.cache_data moves to main.py |
| load_osm_points | data_acquisition/infrastructure/osm_loader.py | yes, caching moves to main.py |
| preprop_resid | data_acquisition/infrastructure/residents_loader.py | no |
| assign_area (spatial join) | geo_analysis/infrastructure/area_repository.py | no, GeoPandas stays in the adapter |
| filter_category, category_options | geo_analysis/domain/filters.py | no, pandas only (unused today, kept for categories) |
| residents_by_area | geo_analysis/infrastructure/area_repository.py | no |
| aggregate: counting points per area | geo_analysis/infrastructure/area_repository.py | yes, GeoPandas stays in the adapter |
| aggregate: indicator if/elif + 500-residents rule | geo_analysis/domain/indicators.py | yes, becomes Count / PerKm2 / PerTenThousandResidents (Strategy) |
| least_served: ranking + AssessmentRule | geo_analysis/domain/ranking.py | yes, share_no_access from the GeoDataFrame goes to the adapter |
| quality_report | geo_analysis/domain/quality.py + adapter | yes, rules in domain, geometry checks in adapter |
| make_map (Folium) | visualization/infrastructure/map_builder.py | no |
| prepare_source (@st.cache_data) | main.py | yes, caching belongs to the interface |
| make_streamlit_app | main.py | yes, widgets stay, computing moves to the use case |
| chat.build_context | chatbot_reporting/application/briefing.py | yes, reuses the domain share_no_access (DRY: today computed twice) |
| chat._stream_answer (OpenAI) | chatbot_reporting/infrastructure/openai_client.py | yes, implements LLMClient, plus FakeClient |
| chat.render_chat, _secret | main.py | yes, Streamlit belongs to the interface |

## Package diagram (arrows = allowed imports)

```mermaid
graph TD
    main[main.py - interface + composition root] --> app[geo_analysis/application]
    main --> infra[geo_analysis/infrastructure]
    infra --> app
    infra --> domain[geo_analysis/domain]
    app --> domain
    chat_app[chatbot_reporting/application] --> app
    chat_infra[chatbot_reporting/infrastructure] --> chat_app
    vis[visualization/infrastructure] --> app
    domain --> shared[shared]
```