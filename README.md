# Washington, DC Missed Collection Analysis

> [!NOTE]
> The technical documentation in this repository's Markdown files (`README.md`, `Agents.md`) is structured specifically for automated agents, indexing, and technical architecture reference. The actual human-written and human-readable content, investigative narrative, and interactive analyses are published on the rendered site—particularly the **[Operational Report](https://zacheadams.github.io/dc-missed-collection-analysis/report.html)**, alongside the **[Project Hub](https://zacheadams.github.io/dc-missed-collection-analysis/)**, **[Interactive Map Explorer](https://zacheadams.github.io/dc-missed-collection-analysis/map.html)**, and **[Tables and Graphs](https://zacheadams.github.io/dc-missed-collection-analysis/tables.html)**.

An open spatial analysis and interactive mapping application evaluating Washington, DC Department of Public Works (DPW) missed trash (`S0441`) and missed recycling (`S0321`) 311 service requests.

This resource provides an operational proof of concept for the DC Department of Public Works (DPW), route supervisors, and data analytics teams, while providing accessible spatial intelligence for Advisory Neighborhood Commissioners (ANCs), Councilmembers, policy analysts, and residents to understand waste collection reliability, routing bottlenecks, and service recurrence.

---

## Applications

- **Project Hub ([`index.html`](https://zacheadams.github.io/dc-missed-collection-analysis/))**: Central portal displaying 180-day executive performance metrics, project methodology, and entry points to the interactive map, report, and tables/graphs.
- **Interactive Map Application ([`map.html`](https://zacheadams.github.io/dc-missed-collection-analysis/map.html))**: Dedicated spatial explorer featuring local offline Stamen Toner cartography (zooms 11 to 17), cascading Ward/ANC/SMD filters, DPW trash/recycling route polygon overlays (`assets/css/map.css` & `assets/js/map.js`), and contextual PDF and PNG map exports.
- **Operational Report ([`report.html`](https://zacheadams.github.io/dc-missed-collection-analysis/report.html))**: Municipal narrative report featuring investigative context, DPW oversight history, routing analysis, and strategic policy recommendations for District leadership.
- **Tables and Graphs ([`tables.html`](https://zacheadams.github.io/dc-missed-collection-analysis/tables.html))**: Dedicated data visualizations and operational tables featuring Ward volume and repeat breakdown charts, day-of-week collection distributions, service area and route scatterplot, and bidirectional sortable Ward, ANC, and 223-Route performance tables with CSV and PDF exports.

### Viewing Locally
```bash
# Clone the repository
git clone https://github.com/zacheadams/dc-missed-collection-analysis.git
cd dc-missed-collection-analysis

# Start a local web server (enables asynchronous map data loading)
python3 -m http.server 8000

# Open applications in your browser:
# Project Hub:        http://localhost:8000/index.html
# Interactive Map:    http://localhost:8000/map.html
# Operational Report: http://localhost:8000/report.html
# Tables and Graphs:  http://localhost:8000/tables.html
```

---

## Automated Data Refresh & Pipeline

This repository includes an automated, incremental data pipeline that keeps the application up to date:

- **GitHub Actions Automation**: A GitHub Actions workflow (`.github/workflows/update_data.yml`) checks out `dc-311-sentinel` alongside this repository and runs on demand via manual `workflow_dispatch`.
- **Shared 311 Warehouse & Boundaries**: Rather than storing a duplicate 311 JSON archive or duplicate Ward/SMD GeoJSONs, `scripts/sentinel_source.py` queries `S0441` and `S0321` directly from `../dc-311-sentinel/data/warehouse.duckdb` (`duckdb` in `requirements.txt`) and reads `dc_smds.geojson` / `dc_wards.geojson` from `../dc-311-sentinel/data/`.
- **Automatic GitHub Pages Deployment**: Any detected data or application changes are automatically committed by `github-actions[bot]` and pushed to `main`, triggering instantaneous GitHub Pages redeployment.

### Running the Pipeline Locally
```bash
# Build from the sibling dc-311-sentinel DuckDB warehouse (auto-uses ../dc-311-sentinel/.venv if needed)
python3 scripts/update_pipeline.py

# Refresh dc-311-sentinel first, then rebuild missed-collections
python3 scripts/update_pipeline.py --refresh-sentinel

# Run automated unit tests and tooltip/artifact verification
python3 -m unittest discover -s tests -v
python3 scripts/verify_route_tooltips.py
```

---

## Key Analytical Findings: Ward & SMD Level

The application visualizes recent 180-day and 30-day DPW missed collection requests directly from the shared `dc-311-sentinel` DuckDB warehouse (`S0441` Missed Trash, `S0321` Missed Recycling). For the current 180-day snapshot (**2026-06-15 to 2026-12-12**):
- **Total Requests (180 Days)**: **15,339** across **9,279** unique addresses (**29.3%** multi-day repeat rate; **1.65** requests/address).
- **DPW Routes Covered**: **103 trash routes** and **120 recycling routes**.

Live Ward, ANC, Scheduled Collection Day, and Route breakdowns update on every pipeline run inside `tables.html`, `report.html`, and `map.html`.

---

## Application Architecture & Map Features

- **Public-Domain Census TIGER Basemap**: Uses U.S. Census Bureau TIGERweb Transportation and Hydrography static cached tiles—requiring no third-party API keys or subscription services.
- **Scoped Street Labeling**: Street names remain suppressed at the district-wide level to eliminate visual clutter and render strictly within the focused Ward boundary.
- **Cascading 3-Tier Selectors**: Independent cascading dropdowns for `Ward` > `ANC` > `SMD`, dynamically populated based on parent selection and bidirectionally synchronized with map clicks, the search bar, and breadcrumb trails.
- **WCAG AAA Tooltips**: High-contrast tooltip styling (`#090d16` background, `#38bdf8` border, and bright `#ffffff`/`#facc15` typography) ensuring readability across all basemap contrast levels.
- **Self-Contained Export Capability**: Each visualization contains an explicit time period subtitle and an inline footnote documenting the data source and temporal scope, enabling clean standalone screenshots for policy memos and community communications.
- **Full Smooth Scroll-to-Zoom**: Enabled directly on the map viewport (`scrollWheelZoom: true`).
- **Interactive Route Polygon Overlays**: Selectable DPW Trash Routes and Recycling Routes catchment polygons with precomputed neighborhood, Ward, and ANC alignments (`1A < ... < 3/4G < ... < 8F`).

---

## Repository Structure

```
dc-missed-collection-analysis/
├── .github/
│   └── workflows/
│       └── update_data.yml             # Weekly scheduled & on-demand GitHub Actions workflow
├── Agents.md                          # Repository engineering standards and agent instructions
├── index.html                         # Central project hub and summary portal
├── map.html                           # Dedicated interactive map explorer (Stamen Toner)
├── report.html                        # Unified operational report
├── tables.html                        # Interactive Ward, ANC, Day-of-Week, and Route tables & charts
├── README.md                          # Project overview and documentation
├── .gitignore                         # Standard version control ignore rules
├── assets/
│   ├── css/map.css                    # Extracted map application styles
│   ├── js/map.js                      # Extracted map application runtime
│   └── vendor/                        # Offline third-party client libraries (sub-5MB)
│       ├── leaflet/                   # Leaflet 1.9.4 engine and styles
│       ├── chartjs/                   # Chart.js 4.4.1
│       ├── jspdf/                     # jsPDF 2.5.1
│       └── html2canvas/               # html2canvas 1.4.1
├── tiles/                             # Offline Stamen Toner tiles for DC (zooms 11 to 17, Light & Blacklite)
├── data/                              # Aggregated datasets and route/neighborhood geometries (311 requests, SMDs, and Wards read from ../dc-311-sentinel/data/)
│   ├── route_stats.json               # Precomputed DPW route-level performance and repeat metrics (180d window)
│   ├── route_areas.json               # Precomputed spatial intersections mapping routes to neighborhoods & ANCs
│   ├── smd_address_stats.json         # SMD address-level deduplication metrics (180d window)
│   ├── dc_map_data_v2.json            # 180d & 30d map payload with route geometries and area annotations
│   ├── dc_neighborhood_clusters.geojson # 46 official DC Neighborhood Cluster boundaries
│   ├── dc_neighborhoods.geojson       # 132 DC Neighborhood point locations
│   ├── dc_trash_routes.geojson        # 140 DPW trash collection routes (polygons)
│   └── dc_recycle_routes.geojson      # 173 DPW recycling collection routes (polygons)
├── tests/                             # Automated unit and HTML/JSON verification suite
└── scripts/                           # Reproducible analysis and build pipelines
    ├── update_pipeline.py             # Master pipeline orchestrator (verify/refresh sentinel -> calculate -> compile)
    ├── sentinel_source.py             # Shared loader for ../dc-311-sentinel warehouse, boundaries, and dc_shared/
    ├── update_map_data.py             # Computes 180d & 30d SMD & Ward metrics for interactive map
    ├── analyze_repeat_addresses.py    # Computes address deduplication and repeat metrics for SMDs
    ├── compute_route_stats.py         # Performs spatial ray-casting to compute DPW route metrics
    ├── compute_route_areas.py         # Performs spatial intersection to map routes to neighborhoods/ANCs
    ├── download_toner_tiles.py        # Subsets and downloads Stamen Toner tiles for DC (zooms 11 to 17)
    ├── download_vendor_assets.py      # Downloads & SHA-256 verifies client-side libraries into assets/vendor/
    ├── verify_route_tooltips.py       # Verifies route spatial boundaries, tooltips, and UI contracts
    ├── build_index_page.py            # Compiles index.html (Central Project Hub)
    ├── build_page.py                  # Compiles map.html (Dedicated Interactive Map)
    ├── build_report_page.py           # Compiles report.html (Unified Operational Report)
    └── build_tables_page.py           # Compiles tables.html (Tables and Graphs)
```

---

## Data Sources & Attribution

- **311 Service Requests**: [Open Data DC](https://opendata.dc.gov/) • DC Department of Public Works (DPW) Service Requests FeatureServer (`S0441`: Missed Trash, `S0321`: Missed Recycling).
- **Geographic Boundaries**: [DC Office of Planning / DC GIS](https://opendata.dc.gov/) • 2023 Single Member District (SMD), Ward, and Neighborhood Cluster Boundaries.
- **DPW Collection Routes**: [Open Data DC](https://opendata.dc.gov/) • Department of Public Works Trash and Recycling Routes.
- **Basemap Cartography**: Stamen Toner by Stamen Design, under CC BY 3.0. Data by OpenStreetMap, under ODbL (hosted on Stadia Maps). Backup support for U.S. Census Bureau TIGERweb.

---

## License

This project is licensed under the [MIT License](LICENSE). All underlying government data sources are public domain.
