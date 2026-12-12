#!/usr/bin/env python3
"""
Compiles the Dedicated Interactive Map Application (map.html).
Static CSS and runtime JS are externalized to assets/css/map.css and assets/js/map.js.
Strictly zero emojis across UI and code.
"""

import json
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))

from sentinel_source import ensure_shared_package  # noqa: E402

ensure_shared_package()
from dc_shared.config import get_ward_councilmembers  # noqa: E402
from dc_shared.io_utils import atomic_write_text  # noqa: E402
from dc_shared.ui_helpers import render_theme_init_script, safe_json_for_script  # noqa: E402

ROUTE_STATS_KEEP_KEYS = (
    "route_id",
    "total",
    "unique_addrs",
    "repeat_rate",
    "area_sq_mi",
    "density",
    "ward",
    "neighborhoods",
    "ancs",
    "area_desc",
    "schedule",
    "day",
    "metrics_30d",
)


def _prune_route_entry(entry, ra_entry, col_day):
    area_sq_mi = ra_entry.get("area_sq_mi", 0.0)
    m30 = dict(entry.get("metrics_30d", {}))
    m30["density"] = round(m30.get("total", 0) / area_sq_mi, 1) if area_sq_mi > 0 else 0.0
    out = {
        "route_id": entry.get("route_id"),
        "total": entry.get("total", 0),
        "unique_addrs": entry.get("unique_addrs", 0),
        "repeat_rate": entry.get("repeat_rate", 0.0),
        "area_sq_mi": area_sq_mi,
        "density": round(entry.get("total", 0) / area_sq_mi, 1) if area_sq_mi > 0 else 0.0,
        "metrics_30d": {
            k: m30[k]
            for k in ("total", "unique_addrs", "repeat_rate", "density")
            if k in m30
        },
    }
    for key in ("ward", "neighborhoods", "ancs", "area_desc"):
        if ra_entry.get(key):
            out[key] = ra_entry[key]
    if col_day:
        out["schedule"] = col_day
        out["day"] = col_day
    return {k: v for k, v in out.items() if k in ROUTE_STATS_KEEP_KEYS}


def build_map():
    map_data_path = os.path.join(BASE_DIR, "data", "dc_map_data_v2.json")
    route_stats_path = os.path.join(BASE_DIR, "data", "route_stats.json")
    if not os.path.exists(route_stats_path):
        raise FileNotFoundError(
            f"Missing route stats file: {route_stats_path}. Run scripts/compute_route_stats.py first."
        )
    route_areas_path = os.path.join(BASE_DIR, "data", "route_areas.json")

    with open(map_data_path, "r", encoding="utf-8") as f:
        map_data = json.load(f)

    route_areas = {}
    if os.path.exists(route_areas_path):
        with open(route_areas_path, "r", encoding="utf-8") as f:
            route_areas = json.load(f)

    with open(route_stats_path, "r", encoding="utf-8") as f:
        route_stats_raw = json.load(f)

    trash_days_map = {
        f["properties"]["route_area"]: f["properties"].get("days")
        for f in map_data.get("trash_routes", {}).get("features", [])
        if f.get("properties", {}).get("route_area")
    }
    recycle_days_map = {
        f["properties"]["route"]: f["properties"].get("day")
        for f in map_data.get("recycle_routes", {}).get("features", [])
        if f.get("properties", {}).get("route")
    }

    route_stats_lookup = {}
    for r in route_stats_raw.get("trash_routes", []):
        aid = r.get("route_id")
        ra = route_areas.get("trash_routes", {}).get(aid, {})
        sched_val = r.get("schedule")
        col_day = (sched_val if sched_val and sched_val != "Unassigned" else None) or trash_days_map.get(aid)
        route_stats_lookup["trash_" + str(aid)] = _prune_route_entry(r, ra, col_day)

    for r in route_stats_raw.get("recycle_routes", []):
        aid = r.get("route_id")
        ra = route_areas.get("recycle_routes", {}).get(aid, {})
        col_day = recycle_days_map.get(aid) or (
            r.get("schedule") if r.get("schedule") != "Unassigned" else None
        )
        route_stats_lookup["recycle_" + str(aid)] = _prune_route_entry(r, ra, col_day)

    route_stats_json = safe_json_for_script(route_stats_lookup)
    ward_council = {int(k): v for k, v in get_ward_councilmembers().items()}
    ward_council_json = safe_json_for_script(ward_council)
    theme_init_script = render_theme_init_script("dc_map_theme")

    html_page = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Missed Collections • Map</title>

{theme_init_script}
  <link rel="stylesheet" href="assets/vendor/leaflet/leaflet.css" />
  <link rel="stylesheet" href="assets/css/map.css" />

  <script src="assets/vendor/jspdf/jspdf.umd.min.js"></script>
  <script src="assets/vendor/html2canvas/html2canvas.min.js"></script>
</head>
<body>

  <!-- Top Navigation Bar -->
  <nav class="site-nav" aria-label="Primary navigation">
    <div class="nav-brand">
      <a href="index.html" class="nav-title">Missed Collections</a>
      <span class="nav-subtitle">Where—and why—are <span class="kw-trash">trash</span> and <span class="kw-recycle">recycling</span> pickups missed in DC?</span>
    </div>
    <div class="nav-links">
      <a href="index.html" class="nav-link">Index</a>
      <a href="map.html" class="nav-link active" aria-current="page">Map</a>
      <a href="report.html" class="nav-link">Report</a>
      <a href="tables.html" class="nav-link">Tables and Graphs</a>
      <button type="button" onclick="toggleTheme()" class="btn-action" id="theme-toggle-btn" aria-pressed="false">Theme: Light</button>
      <button type="button" onclick="exportMapPdf()" class="btn-action">Export Map (PDF)</button>
      <button type="button" onclick="exportMapPng()" class="btn-action">Export Map (PNG)</button>
    </div>
  </nav>

  <!-- SVG Hatch Patterns for Catchment Routes -->
  <svg id="route-hatch-defs-svg" style="position: absolute; width: 0; height: 0; pointer-events: none;" aria-hidden="true">
    <defs>
      <pattern id="hatch-trash" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
        <line x1="0" y1="0" x2="0" y2="8" stroke="#dc2626" stroke-width="1.8" />
      </pattern>
      <pattern id="hatch-trash-hover" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill="#dc2626" fill-opacity="0.18" />
        <line x1="0" y1="0" x2="0" y2="8" stroke="#dc2626" stroke-width="2.6" />
      </pattern>
      <pattern id="hatch-trash-dark" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
        <line x1="0" y1="0" x2="0" y2="8" stroke="#ef4444" stroke-width="1.8" />
      </pattern>
      <pattern id="hatch-trash-dark-hover" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill="#ef4444" fill-opacity="0.22" />
        <line x1="0" y1="0" x2="0" y2="8" stroke="#ef4444" stroke-width="2.6" />
      </pattern>

      <pattern id="hatch-recycle" width="8" height="8" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
        <line x1="0" y1="0" x2="0" y2="8" stroke="#16a34a" stroke-width="1.8" />
      </pattern>
      <pattern id="hatch-recycle-hover" width="8" height="8" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill="#16a34a" fill-opacity="0.18" />
        <line x1="0" y1="0" x2="0" y2="8" stroke="#16a34a" stroke-width="2.6" />
      </pattern>
      <pattern id="hatch-recycle-dark" width="8" height="8" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
        <line x1="0" y1="0" x2="0" y2="8" stroke="#22c55e" stroke-width="1.8" />
      </pattern>
      <pattern id="hatch-recycle-dark-hover" width="8" height="8" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill="#22c55e" fill-opacity="0.22" />
        <line x1="0" y1="0" x2="0" y2="8" stroke="#22c55e" stroke-width="2.6" />
      </pattern>
    </defs>
  </svg>

  <!-- Main Full-Viewport Map Workspace -->
  <main class="map-workspace" id="map-interactive">
    <div id="map"></div>

    <!-- Map Data Loading Overlay -->
    <div id="map-loading" class="map-loading-overlay" role="status" aria-live="polite">
      <div id="map-loading-box" class="map-loading-box">
        <div class="map-loading-title">Loading Spatial Data...</div>
        <div class="map-loading-sub" id="map-loading-detail">Fetching DC SMDs, Wards, and DPW Routes</div>
      </div>
    </div>

    <!-- Mobile FAB: opens Layers drawer (hidden on desktop via CSS) -->
    <button type="button" class="mobile-fab" id="mobile-fab-filters"
            onclick="toggleDrawer('control')"
            aria-label="Open map layers" aria-expanded="false">
      ☰ Layers
    </button>

    <!-- Backdrop: tap to dismiss any open drawer -->
    <div class="drawer-backdrop" id="drawer-backdrop"
         onclick="closeAllDrawers()" aria-hidden="true"></div>

    <!-- Floating Left Control Panel -->
    <aside class="control-panel" id="control-panel">
      <div class="mobile-control-header" id="ctrl-sheet-handle">
        <div class="sheet-handle"></div>
        <div class="mobile-control-bar">
          <span class="mobile-control-title">Filters &amp; Layers</span>
        </div>
      </div>

      <div class="panel-collapsible-body" id="ctrl-panel-body">
        <div class="period-section">
          <span class="period-label">Analytic Period</span>
          <div class="period-toggle-group">
            <button type="button" class="period-btn active" id="btn-period-180d" aria-pressed="true" onclick="setPeriod('180d')">180 Days</button>
            <button type="button" class="period-btn" id="btn-period-30d" aria-pressed="false" onclick="setPeriod('30d')">30 Days</button>
          </div>
        </div>

        <div class="control-divider"></div>

        <div class="requests-section">
          <span class="period-label">Request Types</span>
          <div class="metric-toggle-group">
            <button type="button" class="metric-btn active" id="btn-total" aria-pressed="true" onclick="setMetric('total')"><span class="kw-combined">Combined</span></button>
            <button type="button" class="metric-btn" id="btn-trash" aria-pressed="false" onclick="setMetric('trash')"><span class="kw-trash">Trash</span></button>
            <button type="button" class="metric-btn" id="btn-recycling" aria-pressed="false" onclick="setMetric('recycling')"><span class="kw-recycle">Recycling</span></button>
          </div>
        </div>

        <div class="control-divider"></div>

        <div class="routes-section">
          <span class="period-label">Pickup Routes</span>
          <div class="metric-toggle-group">
            <button type="button" class="metric-btn" id="btn-route-trash" aria-pressed="false" onclick="setRouteStream('Trash')"><span class="kw-trash">Trash</span></button>
            <button type="button" class="metric-btn" id="btn-route-recycle" aria-pressed="false" onclick="setRouteStream('Recycling')"><span class="kw-recycle">Recycling</span></button>
          </div>
        </div>

        <div class="control-divider"></div>

        <div class="geographic-section">
          <span class="period-label">Geographic Subset</span>
          <div class="search-box">
            <input type="search" id="smd-search" aria-label="Search SMD, ANC, Ward, or Route" placeholder="Search SMD (e.g. 5E03), ANC, or Ward..." oninput="handleSearch(this.value)">
          </div>

          <div class="hierarchy-container">
            <div class="hierarchy-row">
              <label class="hierarchy-label" for="ward-select">Ward</label>
              <select class="hierarchy-select" id="ward-select" onchange="handleWardDropdown(this.value)">
                <option value="all">All Wards (Citywide)</option>
                <option value="1">Ward 1 &bull; Brianne Nadeau</option>
                <option value="2">Ward 2 &bull; Brooke Pinto</option>
                <option value="3">Ward 3 &bull; Matthew Frumin</option>
                <option value="4">Ward 4 &bull; Janeese Lewis George</option>
                <option value="5">Ward 5 &bull; Zachary Parker</option>
                <option value="6">Ward 6 &bull; Charles Allen</option>
                <option value="7">Ward 7 &bull; Wendell Felder</option>
                <option value="8">Ward 8 &bull; Trayon White, Sr.</option>
              </select>
            </div>

            <div class="hierarchy-row">
              <label class="hierarchy-label" for="anc-select">ANC</label>
              <select class="hierarchy-select" id="anc-select" onchange="handleAncDropdown(this.value)" disabled>
                <option value="all">&mdash; Select Ward First &mdash;</option>
              </select>
            </div>

            <div class="hierarchy-row">
              <label class="hierarchy-label" for="smd-select">SMD</label>
              <select class="hierarchy-select" id="smd-select" onchange="handleSmdDropdown(this.value)" disabled>
                <option value="all">&mdash; Select ANC First &mdash;</option>
              </select>
            </div>
          </div>
        </div>

        <div class="control-divider"></div>

        <div>
          <button type="button" id="btn-reset-default" class="btn-action" style="width: 100%; text-align: center; padding: 7px 10px; font-weight: 700; border-radius: 2px;" onclick="resetToDefault()">Reset to Default</button>
        </div>
      </div>
    </aside>

    <!-- Floating Right Inspector Panel -->
    <aside class="inspector-panel" id="inspector-panel">
      <div class="sheet-handle" id="insp-sheet-handle"></div>
      <div class="inspector-header" id="insp-header" onclick="handleInspectorHeaderTap()">
        <div>
          <div class="inspector-title" id="insp-title">District of Columbia</div>
          <div class="inspector-sub" id="insp-sub">Citywide Performance Summary</div>
        </div>
        <div class="mobile-inspector-toggle" id="insp-toggle-icon">&#x25b4;</div>
      </div>

      <div class="inspector-collapsible-body" id="insp-panel-body">
        <div class="inspector-stat-grid">
          <div class="stat-tile" id="insp-tile-total" style="grid-column: span 2;">
            <div class="stat-tile-lbl" id="insp-lbl-1"><span class="kw-combined">Combined</span> Requests</div>
            <div class="stat-tile-val" id="insp-stat-total">0</div>
          </div>
          <div class="stat-tile" id="insp-tile-share" style="display: none;">
            <div class="stat-tile-lbl" id="insp-lbl-2">Percent of Citywide Requests</div>
            <div class="stat-tile-val" id="insp-stat-share">100%</div>
          </div>
          <div class="stat-tile">
            <div class="stat-tile-lbl" id="insp-lbl-3"><span class="kw-trash">Trash</span> (S0441)</div>
            <div class="stat-tile-val kw-trash" id="insp-stat-trash">0</div>
          </div>
          <div class="stat-tile">
            <div class="stat-tile-lbl" id="insp-lbl-4"><span class="kw-recycle">Recycling</span> (S0321)</div>
            <div class="stat-tile-val kw-recycle" id="insp-stat-rec">0</div>
          </div>
        </div>

        <div class="inspector-details" id="insp-details">
          Select any Single Member District or Ward on the map or use the dropdowns on the left to inspect localized performance, repeat rates, and DPW collection schedules.
        </div>

        <div class="inspector-route-box" id="insp-route-box" style="display: none;"></div>
      </div>
    </aside>

    <!-- Floating Legend Panel -->
    <div class="legend-panel">
      <div class="legend-title" id="legend-title"><span class="kw-combined">Combined</span> Requests (180 Days)</div>
      <div class="legend-scale" id="legend-scale"></div>
      <div class="scale-labels" id="legend-labels">
        <span>0</span>
        <span>Low</span>
        <span>High</span>
        <span>Hot Spot</span>
      </div>
    </div>
  </main>

  <script src="assets/vendor/leaflet/leaflet.js"></script>
  <script>
    const WARD_COUNCIL = {ward_council_json};
    const ROUTE_STATS = {route_stats_json};
  </script>
  <script src="assets/js/map.js"></script>
</body>
</html>
'''

    out_map = os.path.join(BASE_DIR, "map.html")
    atomic_write_text(out_map, html_page)
    print(f"Successfully compiled Dedicated Interactive Map: {out_map}")


if __name__ == "__main__":
    build_map()
