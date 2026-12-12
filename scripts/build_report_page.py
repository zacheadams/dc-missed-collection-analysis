#!/usr/bin/env python3
"""
Compiles the Unified Operational Report (report.html).
Presents the comprehensive editorial narrative, investigative context,
and strategic recommendations regarding DC Department of Public Works (DPW)
solid waste collection performance. Provides direct access to Tables and Graphs (tables.html)
and the Interactive Map (map.html).

Strictly adheres to:
- Target audience: DC Department of Public Works (DPW), DC Council, and residents
- Title: 'Missed Collections' with subhead 'Where—and why—are trash and recycling pickups missed in DC?'
- Primary monospace font (IBM Plex Mono)
- Lo-fi black & white design with browser-default light/dark toggle
- Keyword colorization: Trash (Red), Recycling (Green), Combined (Blue)
- No user-facing mentions of paper dimensions (US Letter preserved silently under the hood)
- Zero emojis anywhere in UI or code
- Offline operation via local vendored assets in assets/vendor/
"""

import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NY_TZ = ZoneInfo('America/New_York')

addr_stats_path = os.path.join(BASE_DIR, 'data', 'smd_address_stats.json')
if os.path.exists(addr_stats_path):
    with open(addr_stats_path, 'r', encoding='utf-8') as f:
        _addr_stats = json.load(f)
else:
    _addr_stats = {'citywide': {}, 'wards': {}}

_cw = _addr_stats.get('citywide', {})
_wards_map = _addr_stats.get('wards', {})
_cw_unique = f"{_cw.get('unique_addresses', 0):,}"
_cw_total = f"{_cw.get('total_requests', 0):,}"
_cw_trash = f"{sum(w.get('trash', 0) for w in _wards_map.values()):,}"
_cw_rec = f"{sum(w.get('recycling', 0) for w in _wards_map.values()):,}"
_cw_rep_pct = f"{_cw.get('repeat_rate', 0.0):.1f}%"

# HTML Template
html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Missed Collections • Report</title>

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

    body {{
      font-family: var(--font-mono);
      background-color: var(--bg-page);
      color: var(--text-main);
      line-height: 1.5;
      transition: background-color 0.2s, color 0.2s;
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
      max-width: 1000px;
      margin: 0 auto;
      padding: 24px 20px;
    }}

    /* Header Section */
    .report-header {{
      margin-bottom: 24px;
      padding-bottom: 18px;
      border-bottom: 1px solid var(--border);
    }}

    .report-title {{
      font-size: 26px;
      font-weight: 800;
      color: var(--text-main);
      letter-spacing: -0.02em;
      margin-bottom: 0;
    }}

    /* Report Narrative */
    .report-narrative {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 2px;
      padding: 24px 28px;
      margin-bottom: 32px;
      font-size: 13px;
      line-height: 1.7;
      color: var(--text-main);
      box-shadow: var(--card-shadow);
    }}

    .report-narrative h3 {{
      font-size: 16px;
      font-weight: 800;
      color: var(--text-main);
      letter-spacing: -0.01em;
      margin: 32px 0 14px 0;
      padding-bottom: 6px;
      border-bottom: 1px solid var(--border);
    }}

    .report-narrative h3:first-child {{
      margin-top: 0;
    }}

    .report-narrative p {{
      margin: 0 0 16px 0;
    }}

    .report-narrative p:last-child {{
      margin-bottom: 0;
    }}

    .report-narrative ul {{
      margin: 0 0 16px 24px;
      padding: 0;
    }}

    .report-narrative li {{
      margin-bottom: 8px;
      line-height: 1.6;
    }}

    .report-narrative a {{
      color: var(--accent);
      text-decoration: underline;
      text-underline-offset: 2px;
    }}

    .report-narrative a:hover {{
      color: var(--accent-hover);
    }}

    /* Footer */
    .site-footer {{
      text-align: center;
      padding: 24px 0;
      border-top: 1px solid var(--border);
      font-size: 11px;
      color: var(--text-dim);
      margin-top: 40px;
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
      .btn-action {{
        display: none !important;
      }}
      .page-container {{
        max-width: 100% !important;
        padding: 0 !important;
      }}
      .report-narrative {{
        border: 1px solid #cccccc !important;
        box-shadow: none !important;
        padding: 16px !important;
      }}
      .report-narrative h3 {{
        border-color: #cccccc !important;
        color: #000000 !important;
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
      <a href="index.html" class="nav-link">Index</a>
      <a href="map.html" class="nav-link">Map</a>
      <a href="report.html" class="nav-link active">Report</a>
      <a href="tables.html" class="nav-link">Tables and Graphs</a>
      <button onclick="toggleTheme()" class="btn-action" id="theme-toggle-btn">Theme: Light</button>
      <button onclick="window.print()" class="btn-action">Export Report (PDF)</button>
    </div>
  </nav>

  <div class="page-container">

    <!-- Report Header -->
    <header class="report-header">
      <h1 class="report-title">Report</h1>
    </header>

    <!-- Report Narrative -->
    <div class="report-narrative">
      <h3>Who am I and why did I make this?</h3>

      <p>If you don’t care about my editorialization, and just care about the charts and map alone, you’re wrong (*unless you’ve already read this)! I can’t stop you from skipping context and interpretation, but I think it’s important.</p>

      <p>In early September 2026, the DC Department of Public Works (DPW) launched a <a href="https://dpw.dc.gov/collection-status-map" target="_blank" rel="noopener">Status Collection Map</a>, so that residents serviced by DPW could see when they could expect their <span class="kw-trash">trash</span> or <span class="kw-recycle">recycling</span> to be picked up. Like the actual solid waste service, as of the end of September, that website was still not working as intended.</p>

      <p>I happen to moonlight as an <a href="https://en.wikipedia.org/wiki/Advisory_Neighborhood_Commission" target="_blank" rel="noopener">Advisory Neighborhood Commissioner</a> (ANC), and as part of that, I get some visibility into what happens when resident interactions with city services go sideways. I've seen numerous neighbors' complaints to DPW in that capacity, when their solid waste pickups get missed, and their subsequent begs for help (which I often join in to prod for updates and visibility) are either slowly or insufficiently addressed. Inspired by some of <a href="https://www.axios.com/local/washington-dc/2026/07/31/311-app-alternatives-josh-jacobson-civic-tech-government-tools" target="_blank" rel="noopener">fellow ANC Josh Jacobson’s work</a> creating dashboards to supplant inadequate trackers for kiddie pools and rat treatment, I was motivated to make something better myself. I have lately been a little GIS-curious after being out of that game for about a decade now, and I recently got access to the paid version of Google Gemini, courtesy of a Google Drive family plan upgrade.</p>

      <p>In short, people deserve a functioning local government with services they’re paying for through tax revenue. If they are not receiving those services, they deserve to know why, with a plan to rectify the problem.</p>

      <h3>What am I looking at?</h3>

      <p>I built, with substantial coding assistance from my robot, my own <span class="kw-trash">trash</span> and <span class="kw-recycle">recycling</span> pickup dashboard. Unlike DPW’s status dashboard, the goal is not to show a live map of where the waste has been picked up within the day (I hypothesize few care about the exact moment of pickup). My goal is to identify where there are misses, especially repeat misses, and map the actual geometries (<span class="kw-trash">trash</span> and <span class="kw-recycle">recycling</span> routes and city divisions like Ward or ANC). I have layered into those geometries:</p>

      <ul>
        <li>The frequency of 311 missed collection requests, both over the last 180 days (default) and the last 30 days. This 6-month period notably falls entirely after the <a href="https://51st.news/dc-spent-67-million-cleaning-up-after-januarys-snowstorm/" target="_blank" rel="noopener">Snowcrete debacle</a> and the March 4th DPW Performance Oversight Hearing (<a href="https://video.oct.dc.gov/VOD/DCC/2026_03/03_04_26_PubWorks.html" target="_blank" rel="noopener">VOD</a> + <a href="https://github.com/user-attachments/files/32541391/dpw.responses.to.performance.oversight.questions.pdf" target="_blank" rel="noopener">written responses</a>). If you toggle this off, it dissolves the city divisions.</li>
        <li>You can see “combined” 311 requests (default) or subset to <span class="kw-trash">trash</span> or <span class="kw-recycle">recycling</span>.</li>
        <li>The updated route maps, not easily readable from DPW or other DC sites, are included as polygons. I recommend toggling the 311 requests layer off when viewing this.</li>
        <li>Older street-line route approximations derived from <a href="https://opendata.dc.gov/datasets/DCGIS::trash-and-recycling-collection-points" target="_blank" rel="noopener">collection points</a> have been retired in favor of the authoritative DPW route polygons.</li>
      </ul>

      <h3>Limitations</h3>

      <p>I like putting the limitations <em>before</em> the interpretations so that people can keep them in mind while reading the analytic conclusions. Not to get too into theoryposting here, but it’s incumbent upon me to present you with enough evidence that things are going wrong in the city that you are sufficiently convinced to doubt things are going right.</p>

      <p>The outcome we are trying to identify is missed collections, but our key measurement of that outcome is 311 requests requesting service for a missed collection. Assuming minimal to no false or erroneous requests, we are getting an underestimate of the problem. That assumption seems reasonable because it’s a pain to report on 311, which has had a <a href="https://51st.news/311-app-dc-ouc/" target="_blank" rel="noopener">smattering of issues</a> this year and many have started using <a href="https://snap311.app/" target="_blank" rel="noopener">Snap311</a> instead of the official app. It’s also not hard to assume that the underreporting is data <a href="https://stefvanbuuren.name/fimd/sec-MCAR.html" target="_blank" rel="noopener">missing not at random</a>. Further analysis attempting to predict pickups using sociodemographic factors would be meaningful for assuring an equitable policy intervention.</p>

      <p>The outcome mapped is also a count of 311 requests rather than a rate. Showing a percent of serviced households (or individuals) within the geometry reporting missed service over the time period would adjust for the concentration of serviceable addresses. Including both would be the most informative, but calculating an accurate intersection of routes within political representation boundaries (+ vice versa) and the tickets that fall within those intersections, requires very careful analytic oversight (and the time to provide it). Mark that down for a future feature.</p>

      <h3>District- and Ward-level Takeaways</h3>

      <p>DPW services <a href="https://washingtonian.com/2023/04/21/dcs-new-curbside-composting-program-everything-you-need-to-know/" target="_blank" rel="noopener">over 100,000 households</a> (~105k at last count). Of them, {_cw_unique} unique addresses reported missed <span class="kw-trash">trash</span> or <span class="kw-recycle">recycling</span> pickup service over the last 180 days, a total of {_cw_total} requests ({_cw_trash} <span class="kw-trash">trash</span> and {_cw_rec} <span class="kw-recycle">recycling</span>). {_cw_rep_pct} of households who reported a missed collection in the last 6 months reported another. Many reported numerous times. Wards 7, 5, and especially 4, had the most tickets filed. All Wards, by law, have about the same number of people, though they don’t have the same number of DPW-served addresses. Ward 1 has the highest rate of misses per service address count over the time period. Ward 3 the lowest (~1/5th the rate of Ward 1). Ward 4 has the most service addresses and Ward 2 has the fewest.</p>

      <p>Even with Ward 2’s vanishingly few service addresses, ANC 2B appears to have the highest repeat request rate of any ANC for DPW missed collection tickets. SMD 2B08 has the highest repeat request rate within that ANC. You can see how this landed on my radar, and it’s both reassuring and frustrating to see a problem validated by the data.</p>

      <h3>Routing Takeaways</h3>

      <p>This will sound like a digression, but I think some of the process difficulties can and should inform the conclusions (see: <a href="https://en.wikipedia.org/wiki/The_purpose_of_a_system_is_what_it_does" target="_blank" rel="noopener">POSIWID</a>, <a href="https://en.wikipedia.org/wiki/Form_follows_function" target="_blank" rel="noopener">form follows function</a>). When I initially wrote this up, among other concerns, I was trying to get confirmation of some unusual routes’ existence. If you look at some of the smaller alleys around the city, you’ll find some funny cutouts like <span class="kw-recycle">recycling</span> routes RSP20_2 or RSP50_5 in ANC SMD 2B08, which contain a high concentration of 311 missed <span class="kw-recycle">recycling</span> pickup complaints. But searching for information on DPW service routes is remarkably difficult: I couldn’t find these on the <a href="https://opendata.dc.gov/" target="_blank" rel="noopener">Open Data DC</a> site, nor on basic Google searches. As it turns out, Gemini/Antigravity pulled data from sites I cannot directly access on a web browser using DPW’s <a href="https://experience.arcgis.com/experience/dc136d89551c4a039757659567950c0e/" target="_blank" rel="noopener">Routes Assignment Experience Builder</a> and the DC Office of the Chief Technology Officer’s (OCTO’s) <a href="https://maps2.dcgis.dc.gov/dcgis/rest/services" target="_blank" rel="noopener">REST Services Directory</a>. I was able to eventually confirm these routes exist, but it was not easy.</p>

      <p>For these little routes, I couldn’t figure out the exact expansion of the initialism RSP, but it seemingly stands for <span class="kw-recycle">Recycling</span> Special/Service/Single-stream Program/Packer. For RSP50_5, the 50 is the route group identifier, and the _5 redundantly identifies the day of the week (Friday). For <span class="kw-recycle">recycling</span>, 6 of these are identified: RSP10_1, RSP20_2, RSP21_2, RSP30_3, RSP40_4, RSP50_5. For <span class="kw-trash">trash</span>, 7 of these are identified: IC10, IC11, IC20, IC21, OR11, OR21, and OR30. They don’t denote the special case in the initialisms, which seemingly stands for Inner City/Circle and Outer Ring, but use a similar two digit route group identifier which implies the day of the week.</p>

      <p>The special routes don’t cover a lot of service addresses, but they do seem to have a lot of missed collections. Consider OR30, whose fractional area combined with ~50 requests saw a density of &gt;1,000/sqmi (OR21 saw ~2,000/sqmi on just 2 requests, but the request count and route are too small to see as anything but noise).</p>

      <p>A look at <a href="tables.html">the charts</a> will show you that Monday routes were the least reliable and Thursday routes were the most reliable. I don’t have much to say about this other than it looks like some of you have lucky pickup days assigned and that perhaps sanitation workers take inspiration from Garfield.</p>

      <h3>Hypothesis Generation</h3>

      <p>The clearest overall theme is that DPW is ignoring their massive service problem. Service across all 8 Wards, all 46 ANCs, all 345 SMDs, and all 223 (103 <span class="kw-trash">trash</span> and 120 <span class="kw-recycle">recycling</span>) routes deserve scrutiny. Ask DPW and they might tell you that there are frequent call-outs, which were more intense in the <a href="https://grist.org/extreme-heat/yes-this-summer-really-was-as-hot-as-you-think-it-was/" target="_blank" rel="noopener">hottest summer on record</a>.</p>

      <p>Looking at some of these smaller routes, it’s hard not to think that they’re less resilient to call-outs. If a single person can’t make their shift, does it mean that the route performance is degraded? Some sites skipped? The route skipped entirely that day? To investigate this hypothesis, I FOIA’d (R014873-093026, September 30th, 2026) employee counts and leave per route per day since the beginning of the year. I’ll add any updates here.</p>

      <p>I’ve at least seen incidental sick reporting and route delays, so I know DPW has the historical data to predict this, and regardless of the analysis. Even on its face, they could, should, <em>must</em> hire more people. Less staff leads to more overtime, which leads to more expenditure, which leads to less staff. It’s a vicious cycle.</p>

      <p>It’s also possible that DPW’s community relations team may have inaccurate information on routes. If they don’t share clear and accurate data with the public, it’s certainly possible they don’t share it internally either. It would not surprise me if the reason for repeat misses on some of these routes is that a follow-up collection from a 311 report is routed to the wrong place or the wrong team. They wouldn’t be the only <a href="https://statter911.com/2025/10/19/dc911-more-blown-addresses-new-rules-to-help-hide-mistakes/" target="_blank" rel="noopener">DC agency with that problem</a>.</p>

      <p>DPW could investigate their data and make these changes. DPW could provide updated information to all residents without a FOIA. DPW could improve their infrastructure, physical and digital, instead of allowing it to break and stay broken.</p>

      <h3>Call to Action</h3>

      <p>DPW has not had a good year. But it’s hard to look at the <a href="https://github.com/user-attachments/files/32562927/FY26.Plan.-.DPW.pdf" target="_blank" rel="noopener">FY2026 Performance Plan</a> and think key performance indicators have been met. Sure, residential <span class="kw-trash">trash</span> and <span class="kw-recycle">recycling</span> pickup under the Solid Waste Management Administration isn’t <em>all</em> of what DPW does, but it certainly is one of the most salient touchpoints to the District government. If people don’t get routine service—and worse, if people can no longer depend on reporting missed service—faith in basic functions of local government start to erode pretty quickly. My neighbors have had repeat misses and have been frankly gaslit by absurd responses from DPW and their community relations team, and something’s got to give. We need a real plan, and solid, material change, sooner rather than later.</p>

      <p>If you’re reading this and you’re a resident who’s missed service: keep entering 311 requests, you’re not alone. Write to your ANC, Councilmember, and DPW.</p>

      <p>If you’re reading this and you’re in Council: demand answers from DPW and budget them accordingly for fixes. Make sure leadership is held accountable.</p>

      <p>If you’re reading this and you’re in DPW leadership: figure out route issues (you can use my tool to find the problems!) and adjust accordingly. Hire more people. Get it right, the city depends on you.</p>
    </div>

    <!-- Footer -->
    <footer class="site-footer">
      <p>Last Updated {datetime.now(NY_TZ).strftime('%B %d, %Y')}</p>
    </footer>

  </div>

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

out_report = os.path.join(BASE_DIR, 'report.html')
with open(out_report, 'w', encoding='utf-8') as f:
    f.write(html_content)

print(f"Successfully compiled Unified Operational Report: {out_report}")

if __name__ == '__main__':
    pass
