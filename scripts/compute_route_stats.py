#!/usr/bin/env python3
"""
Computes DPW route performance metrics and exports data/route_stats.json.
Performs spatial point-in-polygon ray casting matching 180-day service requests
against 103 DPW Trash Routes and 120 DPW Recycling Routes.

Strict repository standards:
- Strictly zero emojis across code, logs, and output strings
- Zero third-party pip dependencies (standard library only)
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spatial_utils import is_point_in_poly, get_poly_rings_list, get_bbox
from sentinel_source import ensure_shared_package, load_missed_collection_requests

ensure_shared_package()
from dc_shared.io_utils import atomic_write_json
import json
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NY_TZ = ZoneInfo('America/New_York')

def format_trash_schedule(feats):
    """
    Format collection schedule cleanly:
    - If twice-a-week or contains explicit slash: 'Tuesday/Friday' or 'Monday/Thursday'
    - If split-territory once-a-week: 'Monday or Thursday', 'Tuesday or Friday', etc.
    - If single day: 'Friday', 'Wednesday', etc.
    """
    days_set = set(f['properties'].get('CollectionDays') for f in feats if f['properties'].get('CollectionDays'))
    runs_set = set(f['properties'].get('RunsPerWeek') for f in feats if f['properties'].get('RunsPerWeek'))
    slash_days = [d for d in days_set if '/' in d]
    if slash_days:
        return slash_days[0]
    order = {'Monday': 1, 'Tuesday': 2, 'Wednesday': 3, 'Thursday': 4, 'Friday': 5}
    if 2 in runs_set:
        days = sorted(list(days_set), key=lambda x: (order.get(x, 99), x))
        return '/'.join(days)
    if len(days_set) > 1:
        sorted_days = sorted(list(days_set), key=lambda x: (order.get(x, 99), x))
        if len(sorted_days) == 2:
            return f'{sorted_days[0]} or {sorted_days[1]}'
        else:
            return ', '.join(sorted_days[:-1]) + f', or {sorted_days[-1]}'
    return list(days_set)[0] if days_set else 'Scheduled'

def compute_route_stats():
    # Load datasets
    trash_geo_path = os.path.join(BASE_DIR, 'data', 'dc_trash_routes.geojson')
    rec_geo_path = os.path.join(BASE_DIR, 'data', 'dc_recycle_routes.geojson')
    areas_path = os.path.join(BASE_DIR, 'data', 'route_areas.json')

    all_srs = load_missed_collection_requests()

    # Dynamically slice to the rolling 180-day and 30-day windows
    cutoff_30d_ms = 0
    valid_add_dates = [
        item.get('attributes', item).get('ADDDATE')
        for item in all_srs
        if item.get('attributes', item).get('ADDDATE') is not None
    ]
    if valid_add_dates:
        max_dt_ms = max(valid_add_dates)
        cutoff_180d_ms = max_dt_ms - (180 * 86400 * 1000)
        cutoff_30d_ms = max_dt_ms - (30 * 86400 * 1000)
        srs = [
            item for item in all_srs
            if (item.get('attributes', item).get('ADDDATE') or 0) >= cutoff_180d_ms
        ]
        print(f"Loaded {len(all_srs)} total records; sliced {len(srs)} records for the 180-day window.")
    else:
        srs = []

    with open(trash_geo_path, 'r', encoding='utf-8') as f:
        trash_geo = json.load(f)

    with open(rec_geo_path, 'r', encoding='utf-8') as f:
        rec_geo = json.load(f)

    route_areas = {}
    if os.path.exists(areas_path):
        with open(areas_path, 'r', encoding='utf-8') as f:
            route_areas = json.load(f)

    trash_routes = []
    trash_feats_by_id = defaultdict(list)
    for f in trash_geo['features']:
        polys = get_poly_rings_list(f['geometry'])
        bbox = get_bbox(polys)
        rid = f['properties']['TrashRouteArea']
        trash_feats_by_id[rid].append(f)
        trash_routes.append({
            'id': rid,
            'polys': polys,
            'bbox': bbox,
            'props': f['properties']
        })

    recycle_routes = []
    rec_feats_by_id = defaultdict(list)
    for f in rec_geo['features']:
        polys = get_poly_rings_list(f['geometry'])
        bbox = get_bbox(polys)
        rid = f['properties']['Route']
        rec_feats_by_id[rid].append(f)
        recycle_routes.append({
            'id': rid,
            'polys': polys,
            'bbox': bbox,
            'props': f['properties']
        })

    trash_routes.sort(key=lambda r: str(r['id']))
    recycle_routes.sort(key=lambda r: str(r['id']))

    def find_match(x, y, routes):
        for r in routes:
            if x < r['bbox'][0] or x > r['bbox'][2] or y < r['bbox'][1] or y > r['bbox'][3]:
                continue
            if any(is_point_in_poly(x, y, p) for p in r['polys']):
                return r
        return None

    unique_trash_props = {}
    for r in trash_routes:
        if r['id'] not in unique_trash_props:
            unique_trash_props[r['id']] = r['props']

    unique_rec_props = {}
    for r in recycle_routes:
        if r['id'] not in unique_rec_props:
            unique_rec_props[r['id']] = r['props']

    trash_srs_by_route = defaultdict(list)
    recycle_srs_by_route = defaultdict(list)

    for item in srs:
        attrs = item.get('attributes', item)
        x = attrs.get('LONGITUDE', attrs.get('x'))
        y = attrs.get('LATITUDE', attrs.get('y'))
        service_code = attrs.get('SERVICECODE')

        if x is None or y is None:
            continue

        if service_code == 'S0441':
            matched = find_match(x, y, trash_routes)
            if matched:
                trash_srs_by_route[matched['id']].append(attrs)
        elif service_code == 'S0321':
            matched = find_match(x, y, recycle_routes)
            if matched:
                recycle_srs_by_route[matched['id']].append(attrs)

    def compute_window_metrics(reqs_subset):
        total = 0
        addr_dates = defaultdict(set)
        days_count = defaultdict(int)
        skipped_bad_dates = 0

        for attrs in reqs_subset:
            add_date = attrs.get('ADDDATE')
            dt = None
            if add_date:
                try:
                    if isinstance(add_date, (int, float)):
                        dt = datetime.fromtimestamp(add_date / 1000.0, tz=NY_TZ)
                    else:
                        dt = datetime.fromisoformat(str(add_date).replace('Z', '+00:00')).astimezone(NY_TZ)
                except Exception:
                    dt = None
            if dt is None:
                skipped_bad_dates += 1
                continue

            total += 1
            x_coord = attrs.get('LONGITUDE', attrs.get('x'))
            y_coord = attrs.get('LATITUDE', attrs.get('y'))
            addr = attrs.get('STREETADDRESS') or attrs.get('MARADDRESSREPOSITORYID') or f"COORD_{y_coord}_{x_coord}"
            addr = str(addr).strip().upper()
            days_count[dt.strftime('%A')] += 1
            addr_dates[addr].add(dt.strftime('%Y-%m-%d'))

        if skipped_bad_dates:
            print(f"Warning: skipped {skipped_bad_dates} route requests with missing or invalid ADDDATE.")

        unique_addrs = len(addr_dates)
        repeat_addrs = sum(1 for a, dates in addr_dates.items() if len(dates) >= 2)
        repeat_rate = round(repeat_addrs / unique_addrs * 100, 1) if unique_addrs > 0 else 0.0
        req_per_addr = round(total / unique_addrs, 2) if unique_addrs > 0 else 0.0
        return {
            'total': total,
            'unique_addrs': unique_addrs,
            'repeat_addrs': repeat_addrs,
            'single_addrs': unique_addrs - repeat_addrs,
            'repeat_rate': repeat_rate,
            'req_per_addr': req_per_addr,
            'days_count': dict(days_count)
        }

    def analyze_route(route_id, req_list, props, is_trash=True, custom_sched=None):
        metrics_180d = compute_window_metrics(req_list)
        reqs_30d = [
            attrs for attrs in req_list
            if isinstance(attrs.get('ADDDATE'), (int, float)) and attrs.get('ADDDATE', 0) >= cutoff_30d_ms
        ]
        metrics_30d = compute_window_metrics(reqs_30d)

        if custom_sched:
            sched = custom_sched
        else:
            sched = props.get('CollectionDays') or props.get('CollectionDay') or props.get('Day' if not is_trash else 'DayWeb') or 'Unassigned'

        runs = props.get('RunsPerWeek', props.get('RunsWeb', 1)) if is_trash else 1
        service_area = props.get('ServiceArea', props.get('ServiceAre', 'Outer Ring')) if is_trash else 'Standard'
        status = props.get('Status', 'Active')

        ra = route_areas.get('trash_routes' if is_trash else 'recycle_routes', {}).get(route_id, {})
        if not ra:
            ra = route_areas.get('trash' if is_trash else 'recycle', {}).get(route_id, {})
        ward_val = ra.get('ward') or props.get('Ward') or props.get('ward', '')
        nbh_val = ra.get('neighborhoods') or props.get('Neighborhoods') or props.get('neighborhoods', '')
        anc_val = ra.get('ancs') or props.get('ANCs') or props.get('ancs', '')
        desc_val = ra.get('area_desc') or props.get('AreaDesc') or props.get('area_desc', '')

        return {
            'route_id': route_id,
            'type': 'Trash' if is_trash else 'Recycling',
            'route_name': f"{'Trash' if is_trash else 'Recycling'} Route {route_id}",
            'schedule': sched,
            'service_area': service_area,
            'runs_per_week': runs,
            'status': status,
            'ward': ward_val,
            'neighborhoods': nbh_val,
            'ancs': anc_val,
            'area_desc': desc_val,
            **metrics_180d,
            'metrics_30d': metrics_30d
        }

    trash_out = []
    for r_id, props in unique_trash_props.items():
        reqs = trash_srs_by_route.get(r_id, [])
        sched = format_trash_schedule(trash_feats_by_id[r_id])
        trash_out.append(analyze_route(r_id, reqs, props, is_trash=True, custom_sched=sched))

    recycle_out = []
    for r_id, props in unique_rec_props.items():
        reqs = recycle_srs_by_route.get(r_id, [])
        recycle_out.append(analyze_route(r_id, reqs, props, is_trash=False))

    route_stats_path = os.path.join(BASE_DIR, 'data', 'route_stats.json')
    atomic_write_json(
        route_stats_path,
        {
            'metadata': {
                'period': '180 Days Rolling Window',
                'trash_routes_count': len(trash_out),
                'recycle_routes_count': len(recycle_out),
                'trash_requests_matched': sum(r['total'] for r in trash_out),
                'recycle_requests_matched': sum(r['total'] for r in recycle_out)
            },
            'trash_routes': trash_out,
            'recycle_routes': recycle_out
        },
        indent=2,
    )

    print(f"Successfully computed route statistics -> {route_stats_path} ({len(trash_out)} trash, {len(recycle_out)} recycling)")

if __name__ == '__main__':
    compute_route_stats()