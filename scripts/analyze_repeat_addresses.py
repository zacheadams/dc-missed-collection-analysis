#!/usr/bin/env python3
"""
Compute address deduplication and distinct-day repeat failure metrics across
all 345 DC Single Member Districts (SMDs) and 8 Wards over 180 days.
Outputs data/smd_address_stats.json.
"""

import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spatial_utils import is_point_in_poly, get_poly_rings_list, get_bbox
from sentinel_source import ensure_shared_package, get_boundary_path, load_missed_collection_requests

ensure_shared_package()
from dc_shared.io_utils import atomic_write_json
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from update_map_data import get_smd_ward
NY_TZ = ZoneInfo("America/New_York")

def analyze_repeat_addresses():
    smd_path = get_boundary_path("dc_smds.geojson")
    output_path = os.path.join(BASE_DIR, "data/smd_address_stats.json")

    with open(smd_path, "r", encoding="utf-8") as f:
        smds_geojson = json.load(f)

    all_sr_data = load_missed_collection_requests()

    # Dynamically slice to the rolling 180-day window
    valid_add_dates = [
        item.get("attributes", item).get("ADDDATE")
        for item in all_sr_data
        if item.get("attributes", item).get("ADDDATE") is not None
    ]
    if valid_add_dates:
        max_dt_ms = max(valid_add_dates)
        cutoff_180d_ms = max_dt_ms - (180 * 86400 * 1000)
        sr_data = [
            item for item in all_sr_data
            if (item.get("attributes", item).get("ADDDATE") or 0) >= cutoff_180d_ms
        ]
        print(f"Loaded {len(all_sr_data)} total records; sliced {len(sr_data)} records for 180-day SMD repeat analysis.")
    else:
        sr_data = []

    smd_cache = []
    for feat in smds_geojson["features"]:
        props = feat["properties"]
        smd_id = props.get("SMD_ID")
        anc_id = props.get("ANC_ID")
        ward = get_smd_ward(smd_id, anc_id)
        polys = get_poly_rings_list(feat["geometry"])
        bbox = get_bbox(polys)
        smd_cache.append({
            "smd_id": smd_id,
            "anc_id": anc_id,
            "ward": ward,
            "polys": polys,
            "bbox": bbox,
            "trash": 0,
            "recycling": 0,
            "total": 0,
            "addr_counts": defaultdict(int),
            "addr_dates": defaultdict(set),
            "addr_trash_dates": defaultdict(set),
            "addr_rec_dates": defaultdict(set)
        })

    matched = 0
    unmatched = 0
    for sr in sr_data:
        attrs = sr.get("attributes", {})
        lon = attrs.get("LONGITUDE")
        lat = attrs.get("LATITUDE")
        code = attrs.get("SERVICECODE")
        adddate_ms = attrs.get("ADDDATE")
        addr = attrs.get("STREETADDRESS") or attrs.get("MARADDRESSREPOSITORYID") or f"COORD_{lat}_{lon}"
        addr = str(addr).strip().upper()

        if lon is None or lat is None or adddate_ms is None:
            unmatched += 1
            continue

        dt = datetime.fromtimestamp(adddate_ms / 1000.0, tz=NY_TZ)
        date_str = dt.strftime("%Y-%m-%d")

        found = False
        for smd in smd_cache:
            b = smd["bbox"]
            if b[0] <= lon <= b[2] and b[1] <= lat <= b[3]:
                for poly_rings in smd["polys"]:
                    if is_point_in_poly(lon, lat, poly_rings):
                        smd["total"] += 1
                        smd["addr_counts"][addr] += 1
                        smd["addr_dates"][addr].add(date_str)
                        if code == "S0441":
                            smd["trash"] += 1
                            smd["addr_trash_dates"][addr].add(date_str)
                        else:
                            smd["recycling"] += 1
                            smd["addr_rec_dates"][addr].add(date_str)
                        matched += 1
                        found = True
                        break
            if found:
                break
        if not found:
            unmatched += 1

    print(f"Matched {matched} 180-day records across SMDs, {unmatched} unmatched.")

    city_addrs = defaultdict(set)
    ward_agg = defaultdict(lambda: {
        "total": 0, "trash": 0, "recycling": 0,
        "addrs": defaultdict(set), "smd_count": 0
    })

    smd_results = []
    for s in smd_cache:
        w = s["ward"]
        tot = s["total"]
        trash = s["trash"]
        rec = s["recycling"]

        unique_addrs = len(s["addr_dates"])
        repeat_addrs = sum(1 for a, dates in s["addr_dates"].items() if len(dates) >= 2)
        single_addrs = unique_addrs - repeat_addrs
        repeat_rate = round(repeat_addrs / unique_addrs * 100, 1) if unique_addrs > 0 else 0.0
        repeat_tickets = sum(smd_counts for a, smd_counts in s["addr_counts"].items() if len(s["addr_dates"].get(a, set())) >= 2)
        repeat_days = sum(len(dates) for a, dates in s["addr_dates"].items() if len(dates) >= 2)
        max_days = max([len(dates) for dates in s["addr_dates"].values()]) if s["addr_dates"] else 0

        ward_agg[w]["total"] += tot
        ward_agg[w]["trash"] += trash
        ward_agg[w]["recycling"] += rec
        ward_agg[w]["smd_count"] += 1
        for a, dates in s["addr_dates"].items():
            ward_agg[w]["addrs"][a].update(dates)
            city_addrs[a].update(dates)

        smd_results.append({
            "smd_id": s["smd_id"],
            "anc_id": s["anc_id"],
            "ward": w,
            "total": tot,
            "trash": trash,
            "recycling": rec,
            "unique_addrs": unique_addrs,
            "repeat_addrs": repeat_addrs,
            "single_addrs": single_addrs,
            "repeat_rate": repeat_rate,
            "repeat_tickets": repeat_tickets,
            "repeat_days": repeat_days,
            "max_repeat_days": max_days
        })

    total_city_tickets = matched
    total_city_unique = len(city_addrs)
    total_city_repeat = sum(1 for a, dates in city_addrs.items() if len(dates) >= 2)
    city_repeat_rate = round(total_city_repeat / total_city_unique * 100, 1) if total_city_unique > 0 else 0.0

    payload = {
        "citywide": {
            "total_requests": total_city_tickets,
            "unique_addresses": total_city_unique,
            "repeat_addresses": total_city_repeat,
            "repeat_rate": city_repeat_rate,
            "single_addresses": total_city_unique - total_city_repeat,
            "requests_per_address": round(total_city_tickets / total_city_unique, 2) if total_city_unique > 0 else 0.0
        },
        "wards": {str(w): {
            "total": ward_agg[w]["total"],
            "trash": ward_agg[w]["trash"],
            "recycling": ward_agg[w]["recycling"],
            "unique_addresses": len(ward_agg[w]["addrs"]),
            "repeat_addresses": sum(1 for a, dates in ward_agg[w]["addrs"].items() if len(dates) >= 2),
            "repeat_rate": round(sum(1 for a, dates in ward_agg[w]["addrs"].items() if len(dates) >= 2) / len(ward_agg[w]["addrs"]) * 100, 1) if len(ward_agg[w]["addrs"]) > 0 else 0.0,
            "requests_per_address": round(ward_agg[w]["total"] / len(ward_agg[w]["addrs"]), 2) if len(ward_agg[w]["addrs"]) > 0 else 0.0
        } for w in ward_agg if w is not None},
        "smds": smd_results
    }

    atomic_write_json(output_path, payload, indent=2)

    print(f"Successfully exported address metrics to {output_path}")

if __name__ == "__main__":
    analyze_repeat_addresses()
