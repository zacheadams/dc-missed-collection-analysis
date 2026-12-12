#!/usr/bin/env python3
"""
Automated unit and artifact integrity tests for dc-missed-collections.
Zero external test runner dependencies (standard library unittest only).
Strictly zero emojis.
"""

import json
import os
import re
import sys
import unittest
from collections import defaultdict
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))

from sentinel_source import ensure_shared_package  # noqa: E402

ensure_shared_package()

import compute_route_stats  # noqa: E402
from build_tables_page import DAYS_ORDER, _allocate_route_to_scheduled_days  # noqa: E402
from dc_shared.spatial_utils import (  # noqa: E402
    anc_sort_key,
    compute_polygon_interior_point,
    is_point_in_poly,
    round_coords,
)

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F700-\U0001F77F"
    "\U0001F780-\U0001F7FF"
    "\U0001F800-\U0001F8FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA00-\U0001FA6F"
    "\U0001FA70-\U0001FAFF"
    "\U00002600-\U0000262F"
    "\U00002631-\U000026FF"
    "\U00002702-\U000027B0"
    "\uFE0F"
    "\u200D"
    "]+",
    flags=re.UNICODE,
)


class TestMissedCollectionsPipeline(unittest.TestCase):
    def test_shared_spatial_utils_holes_and_anc_sort(self):
        outer = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]]
        hole = [[3.0, 3.0], [7.0, 3.0], [7.0, 7.0], [3.0, 7.0], [3.0, 3.0]]
        self.assertTrue(is_point_in_poly(1.5, 1.5, [outer, hole]))
        self.assertFalse(is_point_in_poly(5.0, 5.0, [outer, hole]))

        pt = compute_polygon_interior_point([[outer, hole]])
        self.assertIsNotNone(pt)
        self.assertTrue(is_point_in_poly(pt[0], pt[1], [outer, hole]))

        ancs = ["8F", "4A", "3/4G02", "3/4G", "3F", "3/4G01", "1A"]
        self.assertEqual(sorted(ancs, key=anc_sort_key), ["1A", "3F", "3/4G", "3/4G01", "3/4G02", "4A", "8F"])
        self.assertEqual(round_coords([-77.123456, 38.987654], 5), [-77.12346, 38.98765])

    def test_format_trash_schedule_sorting_and_chart3_allocation(self):
        feats = [
            {"properties": {"CollectionDays": "Friday", "RunsPerWeek": 2}},
            {"properties": {"CollectionDays": "Tuesday", "RunsPerWeek": 2}},
        ]
        self.assertEqual(compute_route_stats.format_trash_schedule(feats), "Tuesday/Friday")

        feats_split = [
            {"properties": {"CollectionDays": "Thursday", "RunsPerWeek": 1}},
            {"properties": {"CollectionDays": "Monday", "RunsPerWeek": 1}},
        ]
        self.assertEqual(compute_route_stats.format_trash_schedule(feats_split), "Monday or Thursday")

        # Multi-day scheduled collection allocation conserves 100% of route totals
        target = defaultdict(int)
        _allocate_route_to_scheduled_days(
            {"schedule": "Tuesday/Friday", "total": 10, "days_count": {"Tuesday": 6, "Wednesday": 3, "Friday": 1}},
            target,
        )
        self.assertEqual(sum(target[d] for d in DAYS_ORDER), 10)
        self.assertGreater(target["Tuesday"], target["Friday"])

    def test_compute_route_stats_skips_invalid_adddate(self):
        # Verify ADDDATE=None does not enter day counts or repeat tracking
        ny = ZoneInfo("America/New_York")
        valid_ms = int(datetime(2026, 10, 1, 10, 0, tzinfo=ny).timestamp() * 1000)
        fake_srs = [
            {"attributes": {"ADDDATE": valid_ms, "SERVICECODE": "S0441", "STREETADDRESS": "100 MAIN ST", "LONGITUDE": -77.0, "LATITUDE": 38.9}},
            {"attributes": {"ADDDATE": None, "SERVICECODE": "S0441", "STREETADDRESS": "100 MAIN ST", "LONGITUDE": -77.0, "LATITUDE": 38.9}},
        ]
        with patch.object(compute_route_stats, "load_missed_collection_requests", return_value=fake_srs), \
             patch.object(compute_route_stats, "atomic_write_json") as mock_write:
            compute_route_stats.compute_route_stats()
        self.assertTrue(mock_write.called)
        payload = mock_write.call_args[0][1]
        for r in payload["trash_routes"] + payload["recycle_routes"]:
            for k in r.get("days_count", {}).keys():
                self.assertIn(k, DAYS_ORDER + ["Saturday", "Sunday"])

    def test_live_route_areas_and_map_artifacts(self):
        with open(os.path.join(BASE_DIR, "data", "route_areas.json"), "r", encoding="utf-8") as f:
            ra = json.load(f)
        # Verify 3/4G and 8F multi-ward attribution in live route_areas.json
        ancs_34g_wards = [v["ward"] for v in ra["trash_routes"].values() if "3/4G" in v.get("ancs", "")]
        self.assertTrue(any("Ward 3" in w and "Ward 4" in w for w in ancs_34g_wards))

        with open(os.path.join(BASE_DIR, "data", "route_stats.json"), "r", encoding="utf-8") as f:
            rs = json.load(f)
        with open(os.path.join(BASE_DIR, "tables.html"), "r", encoding="utf-8") as f:
            tables_html = f.read()

        # Verify Chart 3 datasets sum to exact 100% of trash and recycling route totals
        trash_sum_expected = sum(r["total"] for r in rs["trash_routes"])
        rec_sum_expected = sum(r["total"] for r in rs["recycle_routes"])
        m_chart = re.search(
            r"const chartDayVol = new Chart.*?datasets:\s*\[(.*?)\]\s*\}\s*,\s*options:",
            tables_html,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(m_chart)
        arrays = re.findall(r"data:\s*(\[[0-9,\s]+\])", m_chart.group(1))
        self.assertEqual(len(arrays), 2)
        self.assertEqual(sum(json.loads(arrays[0])), trash_sum_expected)
        self.assertEqual(sum(json.loads(arrays[1])), rec_sum_expected)
        self.assertNotIn("html2canvas.min.js", tables_html)

        with open(os.path.join(BASE_DIR, "data", "dc_map_data_v2.json"), "r", encoding="utf-8") as f:
            md = json.load(f)
        self.assertNotIn("trash_routes_lines", md)
        self.assertNotIn("recycle_routes_lines", md)

        with open(os.path.join(BASE_DIR, "map.html"), "r", encoding="utf-8") as f:
            map_html = f.read()
        self.assertIn('href="assets/css/map.css"', map_html)
        self.assertIn('src="assets/js/map.js"', map_html)

        with open(os.path.join(BASE_DIR, "assets", "css", "map.css"), "r", encoding="utf-8") as f:
            map_css = f.read()
        with open(os.path.join(BASE_DIR, "assets", "js", "map.js"), "r", encoding="utf-8") as f:
            map_js = f.read()
        for bad_var in ("--bg-main", "--bg-card", "--accent-trash", "--accent-combined"):
            self.assertNotIn(bad_var, map_css)
            self.assertNotIn(bad_var, map_js)

    def test_strict_zero_emojis_across_repo(self):
        check_exts = (".py", ".html", ".md", ".json", ".yml", ".yaml", ".js", ".css")
        skip_dirs = {".git", ".venv", "tiles", "vendor"}
        for root, dirs, files in os.walk(BASE_DIR):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for fname in files:
                if not fname.endswith(check_exts):
                    continue
                fpath = os.path.join(root, fname)
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()
                m = EMOJI_RE.search(text)
                self.assertIsNone(m, f"Found prohibited emoji in {fpath}: {m.group(0) if m else ''}")


if __name__ == "__main__":
    unittest.main()
