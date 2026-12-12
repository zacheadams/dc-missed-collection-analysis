#!/usr/bin/env python3
"""
Thin compatibility shim importing dc_shared.spatial_utils from dc-311-sentinel.
Strictly zero emojis.
"""

import os
import sys

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from sentinel_source import ensure_shared_package  # noqa: E402

ensure_shared_package()

from dc_shared.spatial_utils import (  # noqa: E402, F401
    anc_sort_key,
    build_geo_hierarchy,
    compute_polygon_interior_point,
    get_bbox,
    get_poly_rings_list,
    is_point_in_poly,
    is_point_in_ring,
)
