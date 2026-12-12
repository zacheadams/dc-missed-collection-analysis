#!/usr/bin/env python3
"""
Compiles the Central Project Hub & Portal (index.html).
Introduces the Washington, DC Missed Collection Analysis project, provides
citywide high-level performance indicators, and directs users to the dedicated
Interactive Map (map.html) and Operational Report (report.html).
Strictly adheres to:
- Primary monospace font (IBM Plex Mono)
- Lo-fi black & white design with browser-default light/dark toggle
- Keyword colorization: Trash (Red), Recycling (Green), Combined (Blue)
- No emojis anywhere in UI, code, or documentation
- Offline-ready, self-contained architecture
"""

import os
import json
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
addr_stats_path = os.path.join(BASE_DIR, 'data', 'smd_address_stats.json')
if not os.path.exists(addr_stats_path):
    raise FileNotFoundError(f"Missing address stats file: {addr_stats_path}. Run scripts/analyze_repeat_addresses.py first.")

with open(addr_stats_path, 'r', encoding='utf-8') as f:
    addr_data = json.load(f)

citywide = addr_data['citywide']
wards_stats = addr_data['wards']

total_trash = sum(wards_stats[str(w)]['trash'] for w in range(1, 9))
total_rec = sum(wards_stats[str(w)]['recycling'] for w in range(1, 9))

html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Missed Collections • Index</title>

  <!-- Self-hosted IBM Plex Mono (loaded via @font-face in CSS) -->

  <style>
    @font-face {{
      font-family: 'IBM Plex Mono';
      font-style: normal;
      font-weight: 400;
      font-display: swap;
      src: url('assets/fonts/IBMPlexMono-Regular.woff2') format('woff2');
    }}
    @font-face {{
      font-family: 'IBM Plex Mono';
      font-style: italic;
      font-weight: 400;
      font-display: swap;
      src: url('assets/fonts/IBMPlexMono-Italic.woff2') format('woff2');
    }}
    @font-face {{
      font-family: 'IBM Plex Mono';
      font-style: normal;
      font-weight: 500;
      font-display: swap;
      src: url('assets/fonts/IBMPlexMono-Medium.woff2') format('woff2');
    }}
    @font-face {{
      font-family: 'IBM Plex Mono';
      font-style: normal;
      font-weight: 600;
      font-display: swap;
      src: url('assets/fonts/IBMPlexMono-SemiBold.woff2') format('woff2');
    }}
    @font-face {{
      font-family: 'IBM Plex Mono';
      font-style: normal;
      font-weight: 700;
      font-display: swap;
      src: url('assets/fonts/IBMPlexMono-Bold.woff2') format('woff2');
    }}
    @font-face {{
      font-family: 'IBM Plex Mono';
      font-style: normal;
      font-weight: 800;
      font-display: swap;
      src: url('assets/fonts/IBMPlexMono-Bold.woff2') format('woff2');
    }}

    :root {{
      --font-mono: 'IBM Plex Mono', monospace;

      /* Light Theme (Default) */
      --bg-page: #f8fafc;
      --bg-surface: #ffffff;
      --bg-card: #ffffff;
      --bg-panel: rgba(255, 255, 255, 0.95);
      --bg-input: #f1f5f9;
      --border: #d4d4d8;
      --border-dark: #18181b;
      --border-focus: #09090b;
      --text-main: #09090b;
      --text-muted: #52525b;
      --text-dim: #71717a;
      --accent: #2563eb;
      --accent-hover: #1d4ed8;
      --trash-color: #dc2626;
      --recycle-color: #16a34a;
      --combined-color: #2563eb;
      --warning-color: #d97706;
      --ward-boundary: #7c3aed;
      --card-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
      --badge-bg: rgba(37, 99, 235, 0.08);
      --badge-border: rgba(37, 99, 235, 0.25);
    }}

    [data-theme="dark"] {{
      /* Dark Theme */
      --bg-page: #09090b;
      --bg-surface: #121215;
      --bg-card: #121215;
      --bg-panel: rgba(18, 18, 21, 0.95);
      --bg-input: #18181b;
      --border: #27272a;
      --border-dark: #3f3f46;
      --border-focus: #f4f4f5;
      --text-main: #f4f4f5;
      --text-muted: #a1a1aa;
      --text-dim: #71717a;
      --accent: #38bdf8;
      --accent-hover: #0284c7;
      --trash-color: #ef4444;
      --recycle-color: #22c55e;
      --combined-color: #38bdf8;
      --warning-color: #f59e0b;
      --ward-boundary: #c084fc;
      --card-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);
      --badge-bg: rgba(56, 189, 248, 0.12);
      --badge-border: rgba(56, 189, 248, 0.3);
    }}

    *, *::before, *::after {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: inherit;
    }}

    input, button, select, textarea, optgroup {{
      font-family: var(--font-mono) !important;
    }}

    body {{
      background-color: var(--bg-page);
      color: var(--text-main);
      font-family: var(--font-mono);
      line-height: 1.5;
      padding-bottom: 80px;
      -webkit-font-smoothing: antialiased;
    }}

    /* Keyword Color Classes */
    .kw-trash {{
      color: var(--trash-color);
      font-weight: 700;
    }}

    .kw-recycle {{
      color: var(--recycle-color);
      font-weight: 700;
    }}

    .kw-combined {{
      color: var(--combined-color);
      font-weight: 700;
    }}

    /* Top Navigation Bar */
    .site-nav {{
      background: var(--bg-panel);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 1000;
      padding: 10px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      transition: background 0.2s, border-color 0.2s;
    }}

    .nav-brand {{
      display: flex;
      flex-direction: column;
    }}

    .nav-title {{
      font-size: 14px;
      font-weight: 800;
      color: var(--text-main);
      letter-spacing: -0.01em;
      text-decoration: none;
    }}

    .nav-subtitle {{
      font-size: 11px;
      color: var(--text-muted);
    }}

    .nav-links {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}

    .nav-link {{
      color: var(--text-muted);
      text-decoration: none;
      font-size: 12px;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 2px;
      border: 1px solid transparent;
      transition: all 0.15s ease;
    }}

    .nav-link:hover {{
      color: var(--text-main);
      border-color: var(--border);
      background: var(--bg-input);
    }}

    .nav-link.active {{
      color: var(--text-main);
      background: var(--badge-bg);
      border-color: var(--badge-border);
      font-weight: 700;
    }}

    .btn-action {{
      background: var(--bg-surface);
      border: 1px solid var(--border);
      color: var(--text-main);
      padding: 5px 10px;
      border-radius: 2px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      font-family: var(--font-mono);
      transition: all 0.15s ease;
    }}

    .btn-action:hover {{
      border-color: var(--text-main);
      background: var(--bg-input);
    }}

    .page-container {{
      max-width: 1100px;
      margin: 0 auto;
      padding: 32px 20px;
    }}

    /* Hero Section: Intro */
    .hero {{
      text-align: center;
      padding: 40px 0 44px 0;
      border-bottom: 1px solid var(--border);
      margin-bottom: 36px;
    }}

    .hero-badge {{
      display: inline-block;
      background: var(--badge-bg);
      border: 1px solid var(--badge-border);
      color: var(--text-main);
      font-size: 11px;
      font-weight: 700;
      padding: 3px 12px;
      border-radius: 2px;
      margin-bottom: 14px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}

    .hero-title {{
      font-size: 32px;
      font-weight: 800;
      color: var(--text-main);
      letter-spacing: -0.02em;
      line-height: 1.2;
      margin-bottom: 14px;
      max-width: 820px;
      margin-left: auto;
      margin-right: auto;
    }}

    .hero-desc {{
      font-size: 13px;
      color: var(--text-muted);
      max-width: 720px;
      margin: 0 auto 28px auto;
      line-height: 1.6;
    }}

    .hero-desc a {{
      color: var(--text-main);
      text-decoration: underline;
      font-weight: 600;
    }}

    .hero-actions {{
      display: flex;
      justify-content: center;
      gap: 12px;
      flex-wrap: wrap;
    }}

    .btn-hero-primary {{
      background: var(--bg-surface);
      border: 1px solid var(--border);
      color: var(--text-main);
      text-decoration: none;
      font-size: 12px;
      font-weight: 700;
      padding: 10px 22px;
      border-radius: 2px;
      transition: all 0.15s ease;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }}

    .btn-hero-primary:hover {{
      border-color: var(--text-main);
      background: var(--bg-input);
    }}

    .btn-hero-secondary {{
      background: var(--bg-surface);
      border: 1px solid var(--border);
      color: var(--text-main);
      text-decoration: none;
      font-size: 12px;
      font-weight: 700;
      padding: 10px 22px;
      border-radius: 2px;
      transition: all 0.15s ease;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }}

    .btn-hero-secondary:hover {{
      border-color: var(--text-main);
      background: var(--bg-input);
    }}

    /* KPI Highlights */
    .kpi-row {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 14px;
      padding-bottom: 36px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 36px;
    }}

    .kpi-box {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 2px;
      padding: 18px;
      text-align: center;
      box-shadow: var(--card-shadow);
    }}

    .kpi-num {{
      font-size: 28px;
      font-weight: 800;
      color: var(--text-main);
      line-height: 1.1;
      margin-bottom: 4px;
    }}

    .kpi-title {{
      font-size: 10px;
      font-weight: 700;
      color: var(--text-dim);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}

    /* References & Acknowledgments Section */
    .references-section {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 2px;
      padding: 24px;
      margin-top: 0;
      margin-bottom: 40px;
      box-shadow: var(--card-shadow);
    }}

    .references-title {{
      font-size: 15px;
      font-weight: 800;
      color: var(--text-main);
      letter-spacing: -0.01em;
      margin-bottom: 16px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 8px;
    }}

    .ref-narrative {{
      font-size: 12px;
      line-height: 1.7;
      color: var(--text-muted);
      margin-bottom: 20px;
      padding: 14px 16px;
      background: var(--bg-input);
      border-left: 3px solid var(--accent);
      border-radius: 2px;
    }}

    .ref-narrative a {{
      color: var(--text-main);
      text-decoration: underline;
      font-weight: 600;
    }}

    .ref-narrative a:hover {{
      color: var(--accent);
    }}

    .ref-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 20px;
    }}

    .ref-heading {{
      font-size: 12px;
      font-weight: 700;
      color: var(--text-main);
      margin-bottom: 8px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }}

    .ref-list {{
      list-style: none;
    }}

    .ref-list li {{
      font-size: 11px;
      color: var(--text-muted);
      margin-bottom: 6px;
      line-height: 1.5;
    }}

    .ref-list li::before {{
      content: "- ";
      color: var(--accent);
      font-weight: 700;
    }}

    .ref-list a {{
      color: var(--accent);
      text-decoration: underline;
    }}

    .ref-list a:hover {{
      color: var(--accent-hover);
    }}

    /* Footer */
    .site-footer {{
      text-align: center;
      padding-top: 24px;
      border-top: 1px solid var(--border);
      font-size: 11px;
      color: var(--text-dim);
    }}

    .site-footer a {{
      color: var(--text-muted);
      text-decoration: none;
    }}

    .site-footer a:hover {{
      color: var(--text-main);
    }}

    /* Print Formatting */
    @media print {{
      @page {{
        size: letter portrait;
        margin: 0.5in;
      }}
      body {{
        background: #ffffff !important;
        color: #000000 !important;
      }}
      .site-nav,
      .hero-actions {{
        display: none !important;
      }}
      .hero,
      .kpi-row,
      .references-section {{
        border: 1px solid #cccccc !important;
        box-shadow: none !important;
        break-inside: avoid;
      }}
    }}
  </style>
</head>
<body>

  <!-- Top Navigation Bar -->
  <nav class="site-nav">
    <div class="nav-brand">
      <a href="index.html" class="nav-title">Missed Collections</a>
      <span class="nav-subtitle">Where—and why—are <span class="kw-trash">trash</span> and <span class="kw-recycle">recycling</span> pickups missed in DC?</span>
    </div>
    <div class="nav-links">
      <a href="index.html" class="nav-link active">Index</a>
      <a href="map.html" class="nav-link">Map</a>
      <a href="report.html" class="nav-link">Report</a>
      <a href="tables.html" class="nav-link">Tables and Graphs</a>
      <button onclick="toggleTheme()" class="btn-action" id="theme-toggle-btn">Theme: Light</button>
      <button onclick="window.print()" class="btn-action">Export (PDF)</button>
    </div>
  </nav>

  <main class="page-container">

    <!-- Hero Section: Index -->
    <section class="hero">
      <h1 class="hero-title">Index</h1>
      <p class="hero-desc">This site provides an interactive map and charts, with a summary report, about missed <span class="kw-trash">trash</span> and <span class="kw-recycle">recycling</span> pickup 311 requests across DC. It does not assign blame to any individuals, only identifies a (series of) problem(s) with solid waste pickup across the city. The aim is to present information in an easily digestible manner, so that the responsible organization, the <a href="https://dpw.dc.gov/" target="_blank" rel="noopener">Department of Public Works</a>, and the <a href="https://dccouncil.gov/committees/committee-on-public-works-and-operations/" target="_blank" rel="noopener">DC Council's Committee on Public Works and Operations</a> (which oversees their performance) can act strategically and solve them.</p>
      <div class="hero-actions">
        <a href="map.html" class="btn-hero-secondary">Map</a>
        <a href="report.html" class="btn-hero-secondary">Report</a>
        <a href="tables.html" class="btn-hero-secondary">Tables and Graphs</a>
      </div>
    </section>

    <!-- Key Metrics Highlight -->
    <section class="kpi-row">
      <div class="kpi-box">
        <div class="kpi-num kw-combined">{citywide['total_requests']:,}</div>
        <div class="kpi-title"><span class="kw-combined">Combined</span> 311 Requests</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-num kw-trash">{total_trash:,}</div>
        <div class="kpi-title">Missed <span class="kw-trash">Trash</span> (S0441)</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-num kw-recycle">{total_rec:,}</div>
        <div class="kpi-title">Missed <span class="kw-recycle">Recycling</span> (S0321)</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-num" style="color: var(--warning-color);">{citywide['repeat_rate']}%</div>
        <div class="kpi-title">Address Recurrence Rate</div>
      </div>
    </section>

    <!-- References & Acknowledgements Section -->
    <section class="references-section">
      <h2 class="references-title">References &amp; Acknowledgements</h2>

      <div class="ref-narrative" style="margin-bottom: 0;">
        <p>This project was built in a <a href="https://ghostty.org/" target="_blank" rel="noopener">Ghostty</a> terminal using <a href="https://antigravity.google/product/antigravity-cli/" target="_blank" rel="noopener">Antigravity-CLI</a> running <a href="https://blog.google/innovation-and-ai/models-and-research/gemini-models/3-8-flash-and-3-8-flash-cyber/" target="_blank" rel="noopener">Gemini Flash 3.8</a>, and is hosted on <a href="https://github.com/" target="_blank" rel="noopener">GitHub</a>. The basemaps are <a href="https://maps.stamen.com/toner/" target="_blank" rel="noopener">Stamen Toner</a>, rendered in <a href="https://leafletjs.com/" target="_blank" rel="noopener">Leaflet.js</a>, with other graphics using <a href="https://www.chartjs.org/" target="_blank" rel="noopener">Chart.js</a>, and exports facilitated using <a href="https://github.com/parallax/jsPDF" target="_blank" rel="noopener">jsPDF</a>. The data used are publicly available thanks to <a href="https://opendata.dc.gov/" target="_blank" rel="noopener">Open Data DC</a>. It was most directly inspired by <a href="https://districtjosh.com/" target="_blank" rel="noopener">Josh Jacobson</a>. Civic coding projects like these are products of frustration (why is it so hard for my neighbors to get <span class="kw-trash">trash</span> and <span class="kw-recycle">recycling</span> picked up) and hope (how can we understand and solve citywide problems to improve our community).</p>
      </div>
    </section>

    <!-- Footer -->
    <footer class="site-footer">
      <p>Last Updated {datetime.now().strftime('%B %d, %Y')}</p>
    </footer>

  </main>

  <script>
    // Theme Management
    function safeGetStorage(key) {{
      try {{ return localStorage.getItem(key); }} catch (_) {{ return null; }}
    }}
    function safeSetStorage(key, val) {{
      try {{ localStorage.setItem(key, val); }} catch (_) {{}}
    }}

    let currentTheme = 'light';
    const savedTheme = safeGetStorage('dc_map_theme');
    if (savedTheme === 'dark' || savedTheme === 'light') {{
      currentTheme = savedTheme;
    }} else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {{
      currentTheme = 'dark';
    }}
    document.documentElement.setAttribute('data-theme', currentTheme);
    const themeBtn = document.getElementById('theme-toggle-btn');
    if (themeBtn) themeBtn.innerText = currentTheme === 'dark' ? 'Theme: Dark' : 'Theme: Light';

    function toggleTheme() {{
      const nextTheme = currentTheme === 'dark' ? 'light' : 'dark';
      setTheme(nextTheme);
    }}

    function setTheme(theme) {{
      currentTheme = theme;
      document.documentElement.setAttribute('data-theme', theme);
      safeSetStorage('dc_map_theme', theme);
      const btn = document.getElementById('theme-toggle-btn');
      if (btn) btn.innerText = theme === 'dark' ? 'Theme: Dark' : 'Theme: Light';
    }}
  </script>
</body>
</html>
"""

out_index = os.path.join(BASE_DIR, 'index.html')
with open(out_index, 'w', encoding='utf-8') as f:
    f.write(html_content)

print(f"Successfully compiled Project Hub: {out_index}")

if __name__ == '__main__':
    pass
