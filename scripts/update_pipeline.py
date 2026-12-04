#!/usr/bin/env python3
"""
Master Data Refresh & Build Pipeline for Washington, DC Missed Collection Analysis.
Reads 311 service requests and DC boundary GeoJSONs from the sibling
dc-311-sentinel repository and its DuckDB warehouse, then executes spatial
calculations, metric aggregations, and HTML compilation for all applications:
- index.html (Central Project Hub)
- map.html (Dedicated Interactive Map Explorer)
- report.html (Unified Operational Report)
- tables.html (Tables and Graphs)

Usage:
  python3 scripts/update_pipeline.py                      # Build from dc-311-sentinel warehouse
  python3 scripts/update_pipeline.py --refresh-sentinel   # Refresh dc-311-sentinel first, then build
  python3 scripts/update_pipeline.py --skip-route-lines   # Skip regenerating DPW street route lines
  python3 scripts/update_pipeline.py --skip-deploy        # Skip building/deploying sibling zach-online via Wrangler

Strictly adheres to:
- No emojis across all logs and outputs
"""

import os
import re
import subprocess
import sys
import time
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))

from sentinel_source import (
    ensure_duckdb_interpreter,
    get_sentinel_dir,
    get_sentinel_python,
    get_warehouse_summary,
)


def run_step(step_num, total_steps, title, func):
    print(f"\n[{step_num}/{total_steps}] {title}...")
    t0 = time.time()
    try:
        func()
        elapsed = time.time() - t0
        print(f"[{step_num}/{total_steps}] Completed in {elapsed:.2f}s")
    except Exception as e:
        print(f"[{step_num}/{total_steps}] Failed: {e}")
        sys.exit(1)


def refresh_sentinel_pipeline():
    sentinel_dir = get_sentinel_dir()
    sentinel_py = get_sentinel_python() or sys.executable
    sentinel_script = os.path.join(sentinel_dir, "scripts", "update_pipeline.py")
    env = dict(os.environ)
    env["SKIP_ZACH_ONLINE_DEPLOY"] = "1"
    subprocess.check_call([sentinel_py, sentinel_script], cwd=sentinel_dir, env=env)


def update_thought_timestamp(slug):
    """Update updatedDate in sibling zach-online/src/content/thoughts/<slug>.md if present."""
    thought_path = os.path.join(
        os.path.dirname(BASE_DIR), "zach-online", "src", "content", "thoughts", f"{slug}.md"
    )
    if not os.path.exists(thought_path):
        return
    with open(thought_path, "r", encoding="utf-8") as f:
        content = f.read()
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    updated, count = re.subn(
        r"^updatedDate:\s*.*$",
        f"updatedDate: {now_iso}",
        content,
        count=1,
        flags=re.MULTILINE,
    )
    if count:
        with open(thought_path, "w", encoding="utf-8") as f:
            f.write(updated)
        print(f"Updated {thought_path} updatedDate -> {now_iso}")


def deploy_zach_online():
    """Build and deploy sibling zach-online via Wrangler if present."""
    zach_dir = os.path.join(os.path.dirname(BASE_DIR), "zach-online")
    if not os.path.exists(zach_dir):
        return
    print("\n=== Building and deploying sibling zach-online via Wrangler ===")
    t0 = time.time()
    env = dict(os.environ)
    env["ASTRO_TELEMETRY_DISABLED"] = "1"
    env.setdefault("CLOUDFLARE_ACCOUNT_ID", "9261ac50c4efaedd4ac813c9aad0590f")
    subprocess.run(["npm", "run", "build"], cwd=zach_dir, env=env, check=True)
    subprocess.run(
        ["npx", "-y", "wrangler", "pages", "deploy", "dist", "--project-name=zach-online", "--branch=main"],
        cwd=zach_dir,
        env=env,
        check=True,
    )
    print(f"=== Deployed zach-online in {time.time() - t0:.2f}s ===")


def verify_sentinel_warehouse():
    count, min_date, max_date = get_warehouse_summary()
    print(
        f"Verified dc-311-sentinel warehouse: {count:,} missed collection records "
        f"({min_date} to {max_date})"
    )


def main():
    ensure_duckdb_interpreter()

    t_start = time.time()
    total_steps = 10
    print("=" * 70)
    print(f"DC Missed Collection Pipeline -- Started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    refresh_sentinel = "--refresh-sentinel" in sys.argv
    skip_route_lines = "--skip-route-lines" in sys.argv

    # Step 1: Verify or refresh shared dc-311-sentinel warehouse
    if refresh_sentinel:
        run_step(
            1,
            total_steps,
            "Refreshing Shared dc-311-sentinel Data & Warehouse",
            refresh_sentinel_pipeline,
        )
    else:
        run_step(
            1,
            total_steps,
            "Verifying Shared dc-311-sentinel DuckDB Warehouse",
            verify_sentinel_warehouse,
        )

    # Step 2: Compute 180-day address deduplication & repeat stats
    from analyze_repeat_addresses import analyze_repeat_addresses
    run_step(2, total_steps, "Computing 180-Day SMD & Ward Address Deduplication", analyze_repeat_addresses)

    # Step 3: Compute route areas, ANCs, and neighborhoods (catchments)
    from compute_route_areas import compute_route_areas
    run_step(3, total_steps, "Computing DPW Catchment Areas, ANCs & Neighborhoods", compute_route_areas)

    # Step 4: Compute route metrics
    from compute_route_stats import compute_route_stats
    run_step(4, total_steps, "Computing DPW Route Performance Metrics", compute_route_stats)

    # Step 5: Generate DPW route line geometries from collection points (with fresh stats and areas)
    if skip_route_lines:
        print(f"\n[5/{total_steps}] Skipping DPW route line generation (--skip-route-lines specified)")
    else:
        from generate_route_lines import generate_route_lines
        run_step(5, total_steps, "Generating DPW Route Line Geometries from Collection Points", generate_route_lines)

    # Step 6: Update map data (180-day default and 30-day windows)
    from update_map_data import update_map_data
    run_step(6, total_steps, "Updating SMD & Ward Map Metrics and Bundling Map Data", update_map_data)

    # Step 7: Build tables.html
    run_step(
        7,
        total_steps,
        "Compiling Tables and Graphs (tables.html)",
        lambda: subprocess.check_call([sys.executable, os.path.join(BASE_DIR, 'scripts', 'build_tables_page.py')])
    )

    # Step 8: Build report.html
    run_step(
        8,
        total_steps,
        "Compiling Unified Operational Report (report.html)",
        lambda: subprocess.check_call([sys.executable, os.path.join(BASE_DIR, 'scripts', 'build_report_page.py')])
    )

    # Step 9: Build map.html
    run_step(
        9,
        total_steps,
        "Compiling Dedicated Interactive Map (map.html)",
        lambda: subprocess.check_call([sys.executable, os.path.join(BASE_DIR, 'scripts', 'build_page.py')])
    )

    # Step 10: Build index.html
    run_step(
        10,
        total_steps,
        "Compiling Central Project Hub (index.html)",
        lambda: subprocess.check_call([sys.executable, os.path.join(BASE_DIR, 'scripts', 'build_index_page.py')])
    )
    update_thought_timestamp("missed-collections")

    skip_deploy = "--skip-deploy" in sys.argv or os.environ.get("SKIP_ZACH_ONLINE_DEPLOY") == "1"
    if not skip_deploy:
        deploy_zach_online()

    total_elapsed = time.time() - t_start
    print("\n" + "=" * 70)
    print(f"Pipeline finished successfully in {total_elapsed:.2f}s!")
    print("=" * 70)


if __name__ == "__main__":
    main()
