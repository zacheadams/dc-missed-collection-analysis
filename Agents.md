# Repository Standards & Agent Instructions

This document codifies development standards, operational conventions, and architectural guidelines for automated agents and developers contributing to `dc-missed-collection-analysis`.

---

## 1. Strict No-Emoji Standard

- **No Emojis Anywhere**: Absolutely no emojis may be used anywhere in the codebase or application.
  - No emojis in HTML markup, navigation bars, buttons, page titles, section headings, or tooltips.
  - No emojis in Chart.js legends, axis titles, or tooltips.
  - No emojis in Python script strings, log outputs, or error messages.
  - No emojis in documentation (`README.md`, `Agents.md`, markdown artifacts), commit messages, or PR descriptions.
- **Iconography**: Use clean, semantic text labels, standard typography, or inline SVG icons when visual indicators are needed.

---

## 2. Typography & Lo-Fi Monochrome Design

- **Primary Monospace Font**:
  - The primary typeface for all applications (`index.html`, `map.html`, `report.html`) must be `IBM Plex Mono`.
  - Body text, navigation elements, KPI cards, buttons, dropdowns, inputs, data tables, and chart labels must use monospace typography.
- **Lo-Fi Black & White Aesthetic**:
  - A clean, technical, lo-fi aesthetic with 1px borders and high contrast.
  - Browser-default light/dark mode detected via `prefers-color-scheme` with manual toggle button in navigation (`[Theme: Light]` / `[Theme: Dark]`) persisted in `localStorage`.
- **Button & Control Border Radius**:
  - Buttons, inputs, badges, cards, table containers, and interactive toggles must use slightly beveled 2px border radius (`border-radius: 2px;`) to avoid excessively rounded or vibecoded aesthetics while maintaining crisp technical styling.
- **Keyword Colorization**:
  - Stream names in body text, metrics, badges, and tables must be color-coded consistently:
    - **Trash**: Red (`#dc2626` / `#ef4444`, CSS class `.kw-trash`)
    - **Recycling**: Green (`#16a34a` / `#22c55e`, CSS class `.kw-recycle`)
    - **Combined / All 311**: Blue (`#2563eb` / `#38bdf8`, CSS class `.kw-combined`)
- **Geographic Column Hierarchy in Tables**:
  - Across all data tables and exports, columns representing geographic jurisdictions must strictly follow: **Ward goes before ANC goes before SMD** (e.g. `Ward` -> `Councilmember` -> `ANC` -> `SMD`).

---

## 3. Map Cartography & Single-Hue Choropleths

- **Local Basemap Tiles (`tiles/light/` & `tiles/blacklite/`)**:
  - Basemap tiles are Stamen Toner, hosted on Stadia Maps, downloaded and stored locally.
  - **Light Mode**: Uses native `stamen_toner` tiles (`tiles/light/{z}/{x}/{y}.png`).
  - **Dark Mode**: Uses native `stamen_toner_blacklite` tiles (`tiles/blacklite/{z}/{x}/{y}.png`).
  - Tiles are strictly subsetted to the District of Columbia boundary polygon for Zooms 11 through 17 (4,567 tiles per variant, maxNativeZoom: 17, maxZoom: 17), eliminating blurriness when zoomed in.
- **Route Overlays**:
  - **Catchment Polygons**: `Trash Routes` and `Recycling Routes` polygons (`dc_trash_routes.geojson` and `dc_recycle_routes.geojson`) representing official DPW geographic collection zones. (Deprecated collection-point street alignment lines have been retired.)
  - Selecting any route populates complete operational intelligence in the Inspector Panel (180d/30d metrics, repeat rate, unique addresses, density, schedule, and neighborhood/ANC breakdown).
- **Single-Hue Relative Intensity Color Ramps**:
  - Choropleth fills must use single-hue intensity gradients (light tint to deep dark shade) rather than multi-hue spectral scales:
    - **Trash Stream**: Light red (`#fecaca`) to deep crimson (`#7f1d1d`).
    - **Recycling Stream**: Light green (`#bbf7d0`) to deep forest green (`#14532d`).
    - **Combined Stream**: Light blue (`#bfdbfe`) to deep navy blue (`#172554`).
- **Permanent Ward Boundaries**:
  - Ward boundaries must remain permanently visible on the map with crisp contrast and dotted black/white outlines (`#000000` light / `#ffffff` dark, `dashArray: '2, 5'`) at all times.
- **Dual Analytic Period Toggle**:
  - The map supports switching between **180-Day** (default) and **30-Day** analysis windows with instantaneous choropleth and inspector metric updates.
- **Census TIGERweb Fallback**:
  - A commented-out configuration block for U.S. Census Bureau TIGERweb transportation and hydrography tile layers must be preserved in `map.html` and `scripts/build_page.py` for contingency use.

---

## 4. Vendored Third-Party Dependencies

- **Local Storage (`assets/vendor/`)**: To ensure complete offline capability and prevent runtime external CDN failures or tracking dependencies, all client-side JavaScript and CSS libraries must be stored locally in `assets/vendor/`.
- **Footprint Budget**: Total vendored script and style payload must remain strictly below 5 MB.
- **Current Vendored Libraries**:
  - `Leaflet` (v1.9.4): Mapping engine (`assets/vendor/leaflet/`)
  - `Chart.js` (v4.4.1): Charting library (`assets/vendor/chartjs/`)
  - `jsPDF` (v2.5.1): Client-side PDF generation (`assets/vendor/jspdf/`)
  - `html2canvas` (v1.4.1): Canvas capture for static exports (`assets/vendor/html2canvas/`)
- **Maintenance**: Automated agents or maintainers updating these libraries in future revisions must verify compatibility, test offline loading, and record version bumps in this document.

---

## 5. Paper Standards & Clean UI

- **US Letter Under the Hood**: All exportable reports, printable views, and generated PDFs must conform strictly to standard American paper dimensions:
  - **US Letter**: 8.5 in x 11.0 in (215.9 mm x 279.4 mm).
  - Do NOT use international A4 (8.27 in x 11.69 in).
  - `@media print` stylesheets must explicitly specify `@page { size: letter portrait; margin: 0.5in; }` or `letter landscape`.
- **Silent Defaults (No UI Sizing Mentions)**:
  - Do not clutter user-facing UI elements, button labels, badges, or headers with paper size mentions (e.g., use "Export Report (PDF)" rather than "Print (US Letter)"). US Letter is the default standard and operates silently.

---

## 6. Target Audience & Operational Grounding

- **Primary Audience**: DC Department of Public Works (DPW), collection route supervisors, and data analytics teams.
- **Operational Proof of Concept**: The application acts as a technical proof-of-concept for route optimization and recurrence tracking, ready for manual review and operational extension.
- **Oversight Grounding**: Analysis integrates DPW's official definition of chronic misses (4 misses in 5 consecutive weeks), route workload balancing (Phase 2 Route Re-Optimization), alley obstruction factors, and the active Office of the District of Columbia Auditor (ODCA) timeliness audit.

---

## 7. Header Hierarchy & Brand Standards

- **Overall Site Header (`.nav-brand`)**: Across all pages (`index.html`, `map.html`, `report.html`), the sticky top navigation header must display:
  - Header (`.nav-title`): **Missed Collections**
  - Subheader (`.nav-subtitle`): **Where—and why—are trash and recycling pickups missed in DC?**
  - Do NOT use the legacy header "DC Missed Collection Analysis" or subheader "Operational Analysis and Solid Waste Management".
- **Page-Level Headers**:
  - `index.html`: Hero header is **Intro** (with no duplicate subheader).
  - `report.html`: Page header (`.report-title`) is **Report** with **no subheader**.
  - `map.html`: Full-screen map explorer inheriting the overall header.

---

## 8. Application Architecture

The repository serves four dedicated applications plus modular externalized assets:
1. `index.html`: Central portal and executive hub displaying citywide KPIs and directing users to the map, report, and tables.
2. `map.html`: Dedicated, full-viewport interactive map explorer backed by external `assets/css/map.css` and `assets/js/map.js`, cascading Ward/ANC/SMD filters, period toggle, route overlays, and contextual exports.
3. `report.html`: Dedicated operational report with narrative investigation, live-templated 180-day figures, and recommendations.
4. `tables.html`: Interactive Ward, ANC, Scheduled Collection Day, and Route scatter charts alongside sortable/filterable tables and CSV/PDF exports.

Legacy duplicate files (`dc_missed_collection_map.html`, `routes.html`, and deprecated route line GeoJSONs) have been removed.

---

## 9. Shared Storage, Code & Automated Tests

- **Shared Package & Warehouse (`dc-311-sentinel`)**: 311 missed-collection records (`S0441`, `S0321`), DC Ward/SMD boundary GeoJSONs (`dc_wards.geojson`, `dc_smds.geojson`), and shared `dc_shared/` modules (`io_utils`, `spatial_utils`, `config`, `ui_helpers`, `deploy`) are loaded from sibling `../dc-311-sentinel` via `scripts/sentinel_source.py` (configurable via `SENTINEL_DIR`).
- **Dependencies**: Pipeline scripts rely on the Python 3 standard library plus `duckdb` (`requirements.txt`, matching `dc-311-sentinel`). When run with system `python3`, `scripts/sentinel_source.py` can also re-exec under `../dc-311-sentinel/.venv/bin/python`.
- **Verification & Tests**: Run `python3 -m unittest discover -s tests -v` and `python3 scripts/verify_route_tooltips.py` to verify spatial calculations, route stats/areas, Chart 3 parity, UI/CSS integrity, and zero-emoji compliance.

---

## 10. Opt-In Production Deployment

- `scripts/update_pipeline.py --deploy` explicitly updates sibling `zach-online` metadata and triggers Wrangler deployment (requires `CLOUDFLARE_ACCOUNT_ID` in the environment; default runs never deploy).

---

## 11. Mobile Responsive Architecture

- **Adaptive Responsive Design**: Do not use a manual mobile toggle; render responsive layouts adaptively via CSS media queries (`@media (max-width: 768px)`) and viewport identification.
- **Mobile Map Control Drawer**: On mobile screens, the top control panel collapses into a slim header bar to maximize cartographic visibility, expanding when tapped.
- **Inspector Bottom Sheet**: The floating inspector transforms into a mobile bottom sheet with an intuitive drag handle (`.sheet-handle`), expanding automatically when geographic entities (SMD, ANC, Ward) are selected.
- **Touch Event Isolation**: Always isolate touch and scroll events on floating panels using `L.DomEvent.disableClickPropagation` and `L.DomEvent.disableScrollPropagation` to prevent accidental map pan or zoom when interacting with panel controls.
- **Touch Target Dimensions**: Maintain a minimum 38px to 44px tap target height for all interactive mobile controls, dropdowns, and layer selection checkboxes.
