/* Client-side Interactive Map Explorer runtime (externalized from build_page.py).
 * Expects global constants WARD_COUNCIL and ROUTE_STATS injected in map.html.
 * Strictly zero emojis.
 */

let MAP_DATA = null;

// State
let selectedWardNum = null;
let selectedAncId = null;
let selectedSmdId = null;
let currentMetric = 'total';
let currentPeriod = '180d';
let currentTheme = document.documentElement.getAttribute('data-theme') || 'light';

function safeGetStorage(key) {
  try { return localStorage.getItem(key); } catch (_) { return null; }
}
function safeSetStorage(key, val) {
  try { localStorage.setItem(key, val); } catch (_) {}
}

function setElText(id, text) {
  const el = document.getElementById(id);
  if (el) el.innerText = text;
}
function setElHtml(id, html) {
  const el = document.getElementById(id);
  if (el) el.innerHTML = html;
}

const trashRouteById = {};
const recycleRouteById = {};
const wardBoundsByNum = {};
const ancBoundsById = {};

// Determine default theme from localStorage or system prefers-color-scheme
if (currentTheme !== 'dark' && currentTheme !== 'light') {
  const savedTheme = safeGetStorage('dc_map_theme');
  if (savedTheme === 'dark' || savedTheme === 'light') {
    currentTheme = savedTheme;
  } else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    currentTheme = 'dark';
  } else {
    currentTheme = 'light';
  }
  document.documentElement.setAttribute('data-theme', currentTheme);
}

// Initialize Map
const map = L.map('map', {
  center: [38.8938, -77.0145],
  zoom: 12,
  zoomControl: false,
  minZoom: 11,
  maxZoom: 17,
  scrollWheelZoom: true
});

L.control.zoom({ position: 'bottomright' }).addTo(map);

// Dedicated Map Panes
map.createPane('tonerBasePane');
map.getPane('tonerBasePane').style.zIndex = 200;

map.createPane('maskPane');
map.getPane('maskPane').style.zIndex = 260;

map.createPane('wardPane');
map.getPane('wardPane').style.zIndex = 320;

map.createPane('smdPane');
map.getPane('smdPane').style.zIndex = 380;

map.createPane('routePane');
map.getPane('routePane').style.zIndex = 420;

function getTileUrl(theme) {
  return theme === 'dark' ? 'tiles/blacklite/{z}/{x}/{y}.png' : 'tiles/light/{z}/{x}/{y}.png';
}

// Basemap: Local Stamen Toner (Zooms 11 to 17)
let baseTileLayer = L.tileLayer(getTileUrl(currentTheme), {
  pane: 'tonerBasePane',
  minZoom: 11,
  maxNativeZoom: 17,
  maxZoom: 17,
  bounds: [[38.7916, -77.1198], [38.9960, -76.9091]],
  attribution: 'Tiles: Stamen Design (CC BY 3.0) | Data: Open Data DC'
}).addTo(map);

map.attributionControl.setPrefix('<a href="https://leafletjs.com" target="_blank" rel="noopener">Leaflet</a>');

/*
 * CENSUS TIGERWEB ALTERNATIVE BASEMAP:
 * To revert to U.S. Census TIGERweb basemaps, uncomment the two layers below:
 *
 * L.tileLayer('https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Transportation/MapServer/tile/{z}/{y}/{x}', {
 *   pane: 'tonerBasePane',
 *   maxZoom: 17,
 *   opacity: 0.95,
 *   attribution: 'U.S. Census Bureau TIGERweb'
 * }).addTo(map);
 *
 * L.tileLayer('https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Hydro/MapServer/tile/{z}/{y}/{x}', {
 *   pane: 'tonerBasePane',
 *   maxZoom: 17,
 *   opacity: 0.75,
 *   interactive: false
 * }).addTo(map);
 */

let smdLayer = null;
let wardLayer = null;
let trashRoutesLayer = null;
let recycleRoutesLayer = null;
let wardMaskLayer = null;
let activeHoverLayer = null;

// Tooltip
const smdTooltip = L.tooltip({
  sticky: true,
  direction: 'top',
  className: 'leaflet-tooltip-smd',
  offset: [0, -10]
});

// Thresholds for dual periods
const THRESHOLDS = {
  '180d': {
    total:     [0, 10, 25, 50, 80, 120, 160],
    trash:     [0,  8, 18, 35, 60,  90, 120],
    recycling: [0,  4, 10, 20, 35,  50,  70]
  },
  '30d': {
    total:     [0, 3, 7, 12, 18, 26, 36],
    trash:     [0, 2, 5,  9, 14, 20, 28],
    recycling: [0, 1, 3,  6,  9, 13, 18]
  }
};

// Single-hue relative intensity color ramps (Light to Dark / Deep)
const PALETTES = {
  total: [
    'rgba(191, 219, 254, 0.45)', // 0: tint
    '#bfdbfe',                    // low
    '#93c5fd',
    '#60a5fa',
    '#3b82f6',
    '#1d4ed8',
    '#172554'                     // deep navy blue
  ],
  trash: [
    'rgba(254, 202, 202, 0.45)', // 0: tint
    '#fecaca',                    // low
    '#f87171',
    '#ef4444',
    '#dc2626',
    '#b91c1c',
    '#7f1d1d'                     // deep dark crimson
  ],
  recycling: [
    'rgba(187, 247, 208, 0.45)', // 0: tint
    '#bbf7d0',                    // low
    '#86efac',
    '#4ade80',
    '#22c55e',
    '#16a34a',
    '#14532d'                     // deep dark forest green
  ]
};

function getSmdMetric(p, metric, period) {
  const mObj = period === '30d' ? p.metrics_30d : p.metrics_180d;
  if (mObj && mObj[metric] !== undefined) return mObj[metric];
  return p[metric] || 0;
}

function getColor(val, metric) {
  if (val <= 0) return currentTheme === 'dark' ? 'rgba(39, 39, 42, 0.3)' : 'rgba(241, 245, 249, 0.45)';
  const th = THRESHOLDS[currentPeriod][metric];
  const pal = PALETTES[metric];
  for (let i = th.length - 1; i >= 0; i--) {
    if (val >= th[i]) return pal[i];
  }
  return pal[0];
}

function getStreamColor(metric) {
  if (metric === 'trash') return currentTheme === 'dark' ? '#ef4444' : '#dc2626';
  if (metric === 'recycling') return currentTheme === 'dark' ? '#22c55e' : '#16a34a';
  return currentTheme === 'dark' ? '#38bdf8' : '#2563eb';
}

function smdStyle(feature) {
  if (!currentMetric) {
    return { fillOpacity: 0, opacity: 0, weight: 0 };
  }
  const p = feature.properties;
  const val = getSmdMetric(p, currentMetric, currentPeriod);
  const isSelected = selectedSmdId === p.smd_id;
  const inAnc = selectedAncId === p.anc_id;
  const inWard = selectedWardNum === p.ward;

  const outlineColor = currentTheme === 'dark' ? '#27272a' : '#71717a';
  const streamColor = getStreamColor(currentMetric);

  if (selectedSmdId) {
    if (isSelected) {
      return {
        fillColor: getColor(val, currentMetric),
        weight: 3.8,
        opacity: 1,
        color: streamColor,
        fillOpacity: 0.95
      };
    } else if (inWard) {
      return {
        fillColor: getColor(val, currentMetric),
        weight: 0.8,
        opacity: 0.6,
        color: streamColor,
        fillOpacity: 0.38
      };
    } else {
      return {
        fillColor: getColor(val, currentMetric),
        weight: 0.4,
        opacity: 0.15,
        color: outlineColor,
        fillOpacity: 0.08
      };
    }
  }

  if (selectedAncId) {
    if (inAnc) {
      return {
        fillColor: getColor(val, currentMetric),
        weight: 2.2,
        opacity: 0.95,
        color: streamColor,
        fillOpacity: val === 0 ? 0.35 : 0.80
      };
    } else {
      return {
        fillColor: getColor(val, currentMetric),
        weight: 0.4,
        opacity: 0.2,
        color: outlineColor,
        fillOpacity: 0.10
      };
    }
  }

  if (selectedWardNum) {
    if (inWard) {
      return {
        fillColor: getColor(val, currentMetric),
        weight: 1.2,
        opacity: 0.95,
        color: streamColor,
        fillOpacity: val === 0 ? 0.35 : 0.80
      };
    } else {
      return {
        fillColor: getColor(val, currentMetric),
        weight: 0.4,
        opacity: 0.25,
        color: outlineColor,
        fillOpacity: 0.14
      };
    }
  }

  return {
    fillColor: getColor(val, currentMetric),
    weight: 0.8,
    opacity: 0.85,
    color: currentTheme === 'dark' ? '#3f3f46' : '#52525b',
    fillOpacity: val === 0 ? 0.25 : 0.72
  };
}

function wardStyle(feature) {
  const isSelected = selectedWardNum === feature.properties.ward;
  return {
    color: currentTheme === 'dark' ? '#ffffff' : '#000000',
    weight: isSelected ? 4.5 : 3.0,
    dashArray: '2, 5',
    lineCap: 'round',
    fill: false,
    interactive: false
  };
}

function updateWardMask() {
  if (wardMaskLayer) {
    map.removeLayer(wardMaskLayer);
    wardMaskLayer = null;
  }
}

// Spatial Index for Route Overlaps
let trashRouteIndex = [];
let recycleRouteIndex = [];

function isPointInRing(x, y, ring) {
  let inside = false;
  const n = ring.length;
  for (let i = 0; i < n; i++) {
    const j = (i - 1 + n) % n;
    const xi = ring[i][0], yi = ring[i][1];
    const xj = ring[j][0], yj = ring[j][1];
    if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) {
      inside = !inside;
    }
  }
  return inside;
}

function isPointInPolygonRings(x, y, rings) {
  if (!isPointInRing(x, y, rings[0])) return false;
  for (let h = 1; h < rings.length; h++) {
    if (isPointInRing(x, y, rings[h])) return false;
  }
  return true;
}

// Canonical Sorting for ANCs and SMDs (Ascending Numerical then Alphabetical)
function compareAnc(a, b) {
  if (!a) return 1;
  if (!b) return -1;
  const cleanA = String(a).replace(/^ANC\s*/i, '').trim();
  const cleanB = String(b).replace(/^ANC\s*/i, '').trim();
  const is34GA = cleanA.startsWith('3/4G');
  const is34GB = cleanB.startsWith('3/4G');
  if (is34GA && !is34GB) {
    const numB = parseInt(cleanB, 10);
    return numB <= 3 ? 1 : -1;
  }
  if (!is34GA && is34GB) {
    const numA = parseInt(cleanA, 10);
    return numA <= 3 ? -1 : 1;
  }
  const matchA = cleanA.match(/^(\d+)([A-Z]+)?(.*)$/);
  const matchB = cleanB.match(/^(\d+)([A-Z]+)?(.*)$/);
  if (matchA && matchB) {
    const numA = parseInt(matchA[1], 10);
    const numB = parseInt(matchB[1], 10);
    if (numA !== numB) return numA - numB;
    const letA = matchA[2] || '';
    const letB = matchB[2] || '';
    if (letA !== letB) return letA.localeCompare(letB);
    return (matchA[3] || '').localeCompare(matchB[3] || '');
  }
  return cleanA.localeCompare(cleanB, undefined, { numeric: true });
}

function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function formatRepName(name) {
  if (!name) return '';
  const trimmed = name.trim();
  if (trimmed.toUpperCase() === 'VACANT') return 'Vacant';
  if (trimmed.toUpperCase() === 'ZACHARY ADAMS' || trimmed.toUpperCase() === 'ZACH ADAMS') return 'Zach Adams';
  return trimmed
    .toLowerCase()
    .replace(/(?:^|\s|[-"'(])\S/g, function(c) {
      return c.toUpperCase();
    })
    .replace(/\bMc([a-z])/g, (_, ch) => 'Mc' + ch.toUpperCase())
    .replace(/\bO'([a-z])/g, (_, ch) => "O'" + ch.toUpperCase());
}

function compareSmd(a, b) {
  if (!a) return 1;
  if (!b) return -1;
  const cleanA = String(a).replace(/^SMD\s*/i, '').trim();
  const cleanB = String(b).replace(/^SMD\s*/i, '').trim();
  const is34GA = cleanA.startsWith('3/4G');
  const is34GB = cleanB.startsWith('3/4G');
  if (is34GA && !is34GB) {
    const numB = parseInt(cleanB, 10);
    return numB <= 3 ? 1 : -1;
  }
  if (!is34GA && is34GB) {
    const numA = parseInt(cleanA, 10);
    return numA <= 3 ? -1 : 1;
  }
  if (is34GA && is34GB) {
    const numA = parseInt(cleanA.substring(4), 10) || 0;
    const numB = parseInt(cleanB.substring(4), 10) || 0;
    return numA - numB;
  }
  const matchA = cleanA.match(/^(\d+)([A-Z]+)(\d+)?/);
  const matchB = cleanB.match(/^(\d+)([A-Z]+)(\d+)?/);
  if (matchA && matchB) {
    const numA = parseInt(matchA[1], 10);
    const numB = parseInt(matchB[1], 10);
    if (numA !== numB) return numA - numB;
    const letA = matchA[2] || '';
    const letB = matchB[2] || '';
    if (letA !== letB) return letA.localeCompare(letB);
    const smdNumA = parseInt(matchA[3] || '0', 10);
    const smdNumB = parseInt(matchB[3] || '0', 10);
    return smdNumA - smdNumB;
  }
  return cleanA.localeCompare(cleanB, undefined, { numeric: true });
}

function formatSortedAncs(ancsStr) {
  if (!ancsStr) return '';
  const rawList = ancsStr.replace(/^ANC\s*/i, '').split(',');
  const ancs = Array.from(new Set(rawList.map(a => a.trim()).filter(Boolean)));
  ancs.sort(compareAnc);
  return ancs.length > 0 ? ('ANC ' + ancs.join(', ')) : '';
}

function buildRouteSpatialIndex() {
  trashRouteIndex = [];
  MAP_DATA.trash_routes.features.forEach(f => {
    const geom = f.geometry;
    const ringsList = geom.type === 'Polygon' ? [geom.coordinates] : geom.coordinates;
    let minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
    ringsList.forEach(rings => {
      rings.forEach(ring => {
        ring.forEach(pt => {
          if (pt[0] < minX) minX = pt[0];
          if (pt[0] > maxX) maxX = pt[0];
          if (pt[1] < minY) minY = pt[1];
          if (pt[1] > maxY) maxY = pt[1];
        });
      });
    });
    trashRouteIndex.push({
      bbox: [minX, minY, maxX, maxY],
      ringsList: ringsList,
      route: f.properties.route_area,
      day: f.properties.days,
      ward: f.properties.ward,
      neighborhoods: f.properties.neighborhoods,
      ancs: f.properties.ancs,
      area_desc: f.properties.area_desc
    });
  });

  recycleRouteIndex = [];
  MAP_DATA.recycle_routes.features.forEach(f => {
    const geom = f.geometry;
    const ringsList = geom.type === 'Polygon' ? [geom.coordinates] : geom.coordinates;
    let minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
    ringsList.forEach(rings => {
      rings.forEach(ring => {
        ring.forEach(pt => {
          if (pt[0] < minX) minX = pt[0];
          if (pt[0] > maxX) maxX = pt[0];
          if (pt[1] < minY) minY = pt[1];
          if (pt[1] > maxY) maxY = pt[1];
        });
      });
    });
    recycleRouteIndex.push({
      bbox: [minX, minY, maxX, maxY],
      ringsList: ringsList,
      route: f.properties.route,
      day: f.properties.day,
      ward: f.properties.ward,
      neighborhoods: f.properties.neighborhoods,
      ancs: f.properties.ancs,
      area_desc: f.properties.area_desc
    });
  });
}

function isPointInRoute(index, routeId, latlng) {
  if (!routeId || !latlng) return null;
  const x = latlng.lng;
  const y = latlng.lat;
  for (let i = 0; i < index.length; i++) {
    const item = index[i];
    if (item.route !== routeId) continue;
    if (x < item.bbox[0] || x > item.bbox[2] || y < item.bbox[1] || y > item.bbox[3]) continue;
    for (let j = 0; j < item.ringsList.length; j++) {
      if (isPointInPolygonRings(x, y, item.ringsList[j])) return item;
    }
  }
  return null;
}

function findRouteAtLatLng(index, latlng, preferredRouteId = null) {
  if (preferredRouteId) {
    const pref = isPointInRoute(index, preferredRouteId, latlng);
    if (pref) return pref;
  }
  const x = latlng.lng;
  const y = latlng.lat;
  for (let i = 0; i < index.length; i++) {
    const item = index[i];
    if (preferredRouteId && item.route === preferredRouteId) continue;
    if (x < item.bbox[0] || x > item.bbox[2] || y < item.bbox[1] || y > item.bbox[3]) continue;
    for (let j = 0; j < item.ringsList.length; j++) {
      if (isPointInPolygonRings(x, y, item.ringsList[j])) return item;
    }
  }
  return null;
}

function initSMDLayer() {
  if (smdLayer) map.removeLayer(smdLayer);
  Object.keys(ancBoundsById).forEach(k => delete ancBoundsById[k]);
  smdLayer = L.geoJSON(MAP_DATA.smds, {
    pane: 'smdPane',
    style: smdStyle,
    onEachFeature: function(feature, layer) {
      const p = feature.properties;
      if (p.anc_id && layer.getBounds) {
        const b = layer.getBounds();
        if (b && b.isValid()) {
          if (ancBoundsById[p.anc_id]) ancBoundsById[p.anc_id].extend(b);
          else ancBoundsById[p.anc_id] = L.latLngBounds(b.getSouthWest(), b.getNorthEast());
        }
      }
      layer.on({
        mouseover: function(e) {
          if (activeHoverLayer && activeHoverLayer !== layer) {
            if (!selectedSmdId || selectedSmdId !== activeHoverLayer.feature?.properties?.smd_id) {
              smdLayer.resetStyle(activeHoverLayer);
            }
          }
          activeHoverLayer = layer;
          const streamColor = getStreamColor(currentMetric);
          layer.setStyle({ weight: 3.8, color: streamColor, fillOpacity: 0.88 });
          if (layer.bringToFront) layer.bringToFront();
          const val = getSmdMetric(p, currentMetric, currentPeriod);
          const streamName = currentMetric === 'total' ? 'Combined' : (currentMetric === 'trash' ? 'Trash' : 'Recycling');
          smdTooltip.setContent(`
            <div style="font-weight: 800; font-size: 12px; color: var(--text-main);">SMD ${escapeHtml(p.smd_id)}</div>
            <div style="font-size: 11px; color: var(--text-dim);">ANC ${escapeHtml(p.anc_id)} &bull; Ward ${escapeHtml(p.ward)}</div>
            <div style="margin-top: 4px; font-size: 12px; font-weight: 700; color: ${streamColor};">
              ${val.toLocaleString()} ${streamName} Requests (${currentPeriod === '30d' ? '30d' : '180d'})
            </div>
          `);
          smdTooltip.setLatLng(e.latlng);
          if (!map.hasLayer(smdTooltip)) smdTooltip.openOn(map);
        },
        mousemove: function(e) {
          smdTooltip.setLatLng(e.latlng);
        },
        mouseout: function() {
          if (!selectedSmdId || selectedSmdId !== p.smd_id) {
            smdLayer.resetStyle(layer);
          }
          smdTooltip.close();
        },
        click: function(e) {
          if (selectedSmdId === p.smd_id) {
            resetToDefault();
            return;
          }
          selectHierarchy(p.smd_id);
        }
      });
    }
  }).addTo(map);
}

function initWardLayer() {
  if (wardLayer) map.removeLayer(wardLayer);
  Object.keys(wardBoundsByNum).forEach(k => delete wardBoundsByNum[k]);
  wardLayer = L.geoJSON(MAP_DATA.wards, {
    pane: 'wardPane',
    style: wardStyle,
    onEachFeature: function(feature, layer) {
      const wnum = feature.properties && feature.properties.ward;
      if (wnum != null && layer.getBounds) {
        const b = layer.getBounds();
        if (b && b.isValid()) wardBoundsByNum[wnum] = b;
      }
    }
  }).addTo(map);
}

function ensureSvgPatterns() {
  const template = document.getElementById('route-hatch-defs-svg');
  if (!template) return;
  const defsTemplate = template.querySelector('defs');
  if (!defsTemplate) return;
  document.querySelectorAll('#map svg').forEach(svg => {
    if (!svg.querySelector('#hatch-trash')) {
      let defs = svg.querySelector('defs');
      if (!defs) {
        defs = defsTemplate.cloneNode(true);
        svg.insertBefore(defs, svg.firstChild);
      } else {
        Array.from(defsTemplate.children).forEach(child => {
          if (!defs.querySelector('#' + child.id)) {
            defs.appendChild(child.cloneNode(true));
          }
        });
      }
    }
  });
}

function getTrashRouteStyle() {
  const isDark = currentTheme === 'dark';
  return {
    color: isDark ? '#ef4444' : '#dc2626',
    weight: 1.5,
    opacity: 0.85,
    fill: true,
    fillColor: isDark ? 'url(#hatch-trash-dark)' : 'url(#hatch-trash)',
    fillOpacity: 1.0,
    dashArray: null
  };
}

function getTrashRouteHoverStyle() {
  const isDark = currentTheme === 'dark';
  return {
    color: isDark ? '#fca5a5' : '#991b1b',
    weight: 3.5,
    opacity: 1.0,
    fill: true,
    fillColor: isDark ? 'url(#hatch-trash-dark-hover)' : 'url(#hatch-trash-hover)',
    fillOpacity: 1.0,
    dashArray: null
  };
}

function getRecycleRouteStyle() {
  const isDark = currentTheme === 'dark';
  return {
    color: isDark ? '#22c55e' : '#16a34a',
    weight: 1.5,
    opacity: 0.85,
    fill: true,
    fillColor: isDark ? 'url(#hatch-recycle-dark)' : 'url(#hatch-recycle)',
    fillOpacity: 1.0,
    dashArray: null
  };
}

function getRecycleRouteHoverStyle() {
  const isDark = currentTheme === 'dark';
  return {
    color: isDark ? '#86efac' : '#166534',
    weight: 3.5,
    opacity: 1.0,
    fill: true,
    fillColor: isDark ? 'url(#hatch-recycle-dark-hover)' : 'url(#hatch-recycle-hover)',
    fillOpacity: 1.0,
    dashArray: null
  };
}

let activeHoverRouteLayers = [];
let activeHoverRouteLayer = null;
let selectedRouteId = null;
let selectedRouteStream = null;
let selectedRouteType = '';
let selectedRouteIsLine = false;
let selectedRouteLayers = [];
let selectedRouteLayer = null;
let _hoverRafId = null;
let _pendingHover = null;

function clearRouteSelection() {
  if (selectedRouteLayers.length > 0) {
    selectedRouteLayers.forEach(l => {
      l.setStyle(selectedRouteStream === 'Trash' ? getTrashRouteStyle() : getRecycleRouteStyle());
    });
    selectedRouteLayers = [];
  }
  selectedRouteLayer = null;
  selectedRouteId = null;
  selectedRouteStream = null;
  selectedRouteType = '';
  selectedRouteIsLine = false;
}

function ensureSelectedRoutesOnTop() {
  if (selectedRouteLayers && selectedRouteLayers.length > 0) {
    selectedRouteLayers.forEach(l => {
      if (l && l.bringToFront) l.bringToFront();
    });
  }
}

function clearRouteHover() {
  if (activeHoverRouteLayers.length > 0) {
    activeHoverRouteLayers.forEach(l => {
      if (!selectedRouteLayers.includes(l)) {
        l.setStyle(l._isTrash ? getTrashRouteStyle() : getRecycleRouteStyle());
      }
    });
    activeHoverRouteLayers = [];
  }
  activeHoverRouteLayer = null;
  ensureSelectedRoutesOnTop();
}

function selectRoute(feature, layer, stream) {
  selectedSmdId = null;
  selectedAncId = null;
  selectedWardNum = null;
  updateDropdowns(null, null, null);
  updateWardMask();
  if (smdLayer) smdLayer.setStyle(smdStyle);

  clearRouteSelection();
  clearRouteHover();

  const rId = stream === 'Trash' ? (feature.properties.route_area || feature.properties.route) : feature.properties.route;
  selectedRouteId = rId;
  selectedRouteStream = stream;
  selectedRouteType = ' (polygon)';
  selectedRouteIsLine = false;

  const lookupDict = stream === 'Trash' ? trashRouteById : recycleRouteById;
  const matchingLayers = lookupDict[rId] ? [...lookupDict[rId]] : [];
  let combinedBounds = null;

  matchingLayers.forEach(l => {
    if (l.getBounds) {
      const b = l.getBounds();
      if (b && b.isValid()) {
        if (combinedBounds) combinedBounds.extend(b);
        else combinedBounds = L.latLngBounds(b.getSouthWest(), b.getNorthEast());
      }
    }
  });
  if (matchingLayers.length === 0) {
    matchingLayers.push(layer);
    if (layer.getBounds) combinedBounds = layer.getBounds();
  }

  selectedRouteLayers = matchingLayers;
  selectedRouteLayer = matchingLayers[0];

  const isDark = currentTheme === 'dark';
  const selColor = stream === 'Trash'
    ? (isDark ? '#f87171' : '#b91c1c')
    : (isDark ? '#4ade80' : '#15803d');
  const hatchUrl = stream === 'Trash'
    ? (isDark ? 'url(#hatch-trash-dark-hover)' : 'url(#hatch-trash-hover)')
    : (isDark ? 'url(#hatch-recycle-dark-hover)' : 'url(#hatch-recycle-hover)');

  selectedRouteLayers.forEach(l => {
    l._isLine = false;
    l.setStyle({
      color: selColor,
      weight: 4.5,
      opacity: 1.0,
      fill: true,
      fillColor: hatchUrl,
      fillOpacity: 1.0
    });
    if (l.bringToFront) l.bringToFront();
  });

  if (combinedBounds && combinedBounds.isValid()) {
    map.fitBounds(combinedBounds, { padding: [50, 50], maxZoom: 15, animate: true, duration: 0.55 });
  }

  updateInspectorRoute(feature.properties, stream);
  collapseMobileControlPanel();
}

function scheduleRouteHover(e, layer, isTrash) {
  _pendingHover = { latlng: e.latlng, layer: layer, isTrash: isTrash };
  if (_hoverRafId !== null) return;
  _hoverRafId = requestAnimationFrame(function() {
    _hoverRafId = null;
    if (_pendingHover) {
      const cur = _pendingHover;
      _pendingHover = null;
      handleRouteHover({ latlng: cur.latlng }, cur.layer, cur.isTrash);
    }
  });
}

function handleRouteHover(e, layer, isTrash) {
  const trashActive = map.hasLayer(trashRoutesLayer);
  const recActive = map.hasLayer(recycleRoutesLayer);
  if (!trashActive && !recActive) return;

  const latlng = e.latlng;
  const p = layer.feature && layer.feature.properties;
  let rId = isTrash ? (p.route_area || p.route) : p.route;

  const inSelRec = (selectedRouteId && !selectedRouteIsLine && selectedRouteStream === 'Recycling')
    ? isPointInRoute(recycleRouteIndex, selectedRouteId, latlng)
    : null;
  const inSelTrash = (selectedRouteId && !selectedRouteIsLine && selectedRouteStream === 'Trash')
    ? isPointInRoute(trashRouteIndex, selectedRouteId, latlng)
    : null;

  if (inSelRec) {
    rId = selectedRouteId;
    isTrash = false;
    if (activeHoverRouteLayers.length > 0) {
      clearRouteHover();
    }
    ensureSelectedRoutesOnTop();
  } else if (inSelTrash) {
    rId = selectedRouteId;
    isTrash = true;
    if (activeHoverRouteLayers.length > 0) {
      clearRouteHover();
    }
    ensureSelectedRoutesOnTop();
  } else {
    if (!activeHoverRouteLayers.includes(layer)) {
      clearRouteHover();

      const lookupDict = isTrash ? trashRouteById : recycleRouteById;
      const matchingLayers = lookupDict[rId] ? [...lookupDict[rId]] : [];
      if (matchingLayers.length === 0) matchingLayers.push(layer);

      matchingLayers.forEach(l => {
        l._isTrash = isTrash;
        l._isLine = false;
        if (!selectedRouteLayers.includes(l)) {
          l.setStyle(isTrash ? getTrashRouteHoverStyle() : getRecycleRouteHoverStyle());
        }
      });
      activeHoverRouteLayers = matchingLayers;
      activeHoverRouteLayer = layer;
      ensureSelectedRoutesOnTop();
    }
  }

  let prefTrash = null;
  let prefRec = null;

  if (selectedRouteId && !selectedRouteIsLine) {
    if (selectedRouteStream === 'Trash') prefTrash = selectedRouteId;
    if (selectedRouteStream === 'Recycling') prefRec = selectedRouteId;
  }
  if (!prefTrash && isTrash && rId) prefTrash = rId;
  if (!prefRec && !isTrash && rId) prefRec = rId;

  const tr = trashActive ? findRouteAtLatLng(trashRouteIndex, latlng, prefTrash) : null;
  const rr = recActive ? findRouteAtLatLng(recycleRouteIndex, latlng, prefRec) : null;

  function formatTrashDay(featureDay, routeSchedule) {
    if (!featureDay && !routeSchedule) return 'Scheduled';
    if (routeSchedule && routeSchedule.includes(' or ') && featureDay && !featureDay.includes('/')) {
      return featureDay + ' (Route runs ' + routeSchedule + ')';
    }
    return featureDay || routeSchedule || 'Scheduled';
  }

  function getRoutePeriodMetrics(stats, fallbackProps) {
    const is30 = currentPeriod === '30d';
    const s = stats || {};
    const pProps = fallbackProps || {};
    const m = is30 ? (s.metrics_30d || pProps.metrics_30d || {}) : s;
    const total = m.total != null ? m.total : (is30 ? 0 : (pProps.total || 0));
    const repRate = m.repeat_rate != null ? m.repeat_rate : (is30 ? 0 : (pProps.repeat_rate != null ? pProps.repeat_rate : 0));
    const uniqAddrs = m.unique_addrs != null ? m.unique_addrs : (is30 ? 0 : (pProps.unique_addrs || 0));
    const areaSqMi = s.area_sq_mi || pProps.area_sq_mi || 0;
    const density = m.density != null ? m.density : (areaSqMi > 0 ? (total / areaSqMi).toFixed(1) : (is30 ? 0 : (pProps.density != null ? pProps.density : 0)));
    return { total, repeat_rate: repRate, unique_addrs: uniqAddrs, density };
  }

  const periodTag = currentPeriod === '30d' ? '30d' : '180d';

  function buildSingleRouteTooltipHtml(stream, routeProps, stats, schedText) {
    const isTrashStream = stream === 'Trash';
    const colorVar = isTrashStream ? 'var(--trash-color)' : 'var(--recycle-color)';
    const borderRgba = isTrashStream ? '220,38,38' : '22,163,74';
    const m = getRoutePeriodMetrics(stats, routeProps);
    const ancs = formatSortedAncs(routeProps.ancs || stats.ancs || '');
    return `
      <div style="font-weight: 800; font-size: 12px; color: ${colorVar};">${escapeHtml(stream)} Route ${escapeHtml(routeProps.route)} (Polygon)</div>
      <div style="font-size: 11px; color: var(--text-dim);">${escapeHtml(routeProps.area_desc || 'DPW Catchment Area')}</div>
      ${ancs ? `<div style="font-size: 11px; color: var(--text-dim); margin-top: 1px;">ANCs: <strong style="color: var(--text-main);">${escapeHtml(ancs)}</strong></div>` : ''}
      <div style="font-size: 11px; color: var(--text-dim); margin-top: 1px;">Collection day: ${escapeHtml(schedText)}</div>
      <div style="margin-top: 5px; font-size: 12px; font-weight: 700; color: ${colorVar}; border-top: 1px solid rgba(${borderRgba},0.25); padding-top: 4px;">
        ${(Number(m.total) || 0).toLocaleString()} ${escapeHtml(stream)} Requests (${periodTag})
      </div>
      <div style="font-size: 10px; color: var(--text-muted); margin-top: 2px;">
        Repeat Rate: ${m.repeat_rate != null ? escapeHtml(String(m.repeat_rate)) + '%' : 'N/A'} &bull; ${(Number(m.unique_addrs) || 0).toLocaleString()} unique addresses
      </div>
    `;
  }

  let html = '';

  if (trashActive && recActive) {
    if (tr && rr) {
      const tStats = ROUTE_STATS['trash_' + tr.route] || {};
      const rStats = ROUTE_STATS['recycle_' + rr.route] || {};
      const tM = getRoutePeriodMetrics(tStats, tr);
      const rM = getRoutePeriodMetrics(rStats, rr);
      const tTot = tM.total;
      const rTot = rM.total;
      const combTot = tTot + rTot;
      const tAncs = formatSortedAncs(tr.ancs || tStats.ancs || '');
      const rAncs = formatSortedAncs(rr.ancs || rStats.ancs || '');
      const ancsDisplay = (tAncs && rAncs && tAncs === rAncs) ? tAncs : [tAncs ? `Trash: ${tAncs}` : '', rAncs ? `Recycling: ${rAncs}` : ''].filter(Boolean).join(' &bull; ');
      const tSched = formatTrashDay(tr.day, tStats.schedule);

      html = `
        <div style="font-weight: 800; font-size: 12px; color: var(--text-main);">Route Intersection</div>
        <div style="font-size: 11px; color: var(--text-dim);">${escapeHtml(tr.area_desc || rr.area_desc || 'DPW Catchment Area')}</div>
        ${ancsDisplay ? `<div style="font-size: 11px; color: var(--text-dim); margin-top: 1px;">ANCs: <strong style="color: var(--text-main);">${escapeHtml(ancsDisplay)}</strong></div>` : ''}
        <div style="margin-top: 5px; font-size: 12px; font-weight: 700; color: var(--combined-color); border-top: 1px solid rgba(37,99,235,0.25); padding-top: 4px;">
          ${combTot.toLocaleString()} Combined Requests (${periodTag})
        </div>
        <div style="margin-top: 4px; display: flex; flex-direction: column; gap: 2px; font-size: 11px;">
          <span style="color: var(--trash-color);">Trash (${escapeHtml(tr.route)}): <strong>${tTot.toLocaleString()}</strong> (${escapeHtml(tSched)})</span>
          <span style="color: var(--recycle-color);">Recycling (${escapeHtml(rr.route)}): <strong>${rTot.toLocaleString()}</strong> (${escapeHtml(rr.day)})</span>
        </div>
      `;
    } else if (tr) {
      const tStats = ROUTE_STATS['trash_' + tr.route] || {};
      html = buildSingleRouteTooltipHtml('Trash', tr, tStats, formatTrashDay(tr.day, tStats.schedule));
    } else if (rr) {
      const rStats = ROUTE_STATS['recycle_' + rr.route] || {};
      html = buildSingleRouteTooltipHtml('Recycling', rr, rStats, rr.day || 'Scheduled');
    }
  } else if (trashActive && tr) {
    const tStats = ROUTE_STATS['trash_' + tr.route] || {};
    html = buildSingleRouteTooltipHtml('Trash', tr, tStats, formatTrashDay(tr.day, tStats.schedule));
  } else if (recActive && rr) {
    const rStats = ROUTE_STATS['recycle_' + rr.route] || {};
    html = buildSingleRouteTooltipHtml('Recycling', rr, rStats, rr.day || 'Scheduled');
  }

  if (html) {
    smdTooltip.setContent(html);
    smdTooltip.setLatLng(latlng);
    if (!map.hasLayer(smdTooltip)) smdTooltip.openOn(map);
  } else {
    smdTooltip.close();
  }
}

function handleRouteMouseout() {
  if (_hoverRafId !== null) {
    cancelAnimationFrame(_hoverRafId);
    _hoverRafId = null;
  }
  _pendingHover = null;
  clearRouteHover();
  smdTooltip.close();
}

function initTrashRoutesLayer() {
  trashRoutesLayer = L.geoJSON(MAP_DATA.trash_routes, {
    pane: 'routePane',
    style: getTrashRouteStyle,
    onEachFeature: function(feature, layer) {
      const rid = feature.properties.route_area || feature.properties.route;
      if (rid) {
        if (!trashRouteById[rid]) trashRouteById[rid] = [];
        trashRouteById[rid].push(layer);
      }
      layer.on({
        mouseover: function(e) { handleRouteHover(e, layer, true); },
        mousemove: function(e) { scheduleRouteHover(e, layer, true); },
        mouseout: function() { handleRouteMouseout(); },
        click: function(e) {
          L.DomEvent.stopPropagation(e);
          selectRoute(feature, layer, 'Trash');
        }
      });
    }
  });
}

function initRecycleRoutesLayer() {
  recycleRoutesLayer = L.geoJSON(MAP_DATA.recycle_routes, {
    pane: 'routePane',
    style: getRecycleRouteStyle,
    onEachFeature: function(feature, layer) {
      const rid = feature.properties.route;
      if (rid) {
        if (!recycleRouteById[rid]) recycleRouteById[rid] = [];
        recycleRouteById[rid].push(layer);
      }
      layer.on({
        mouseover: function(e) { handleRouteHover(e, layer, false); },
        mousemove: function(e) { scheduleRouteHover(e, layer, false); },
        mouseout: function() { handleRouteMouseout(); },
        click: function(e) {
          L.DomEvent.stopPropagation(e);
          selectRoute(feature, layer, 'Recycling');
        }
      });
    }
  });
}

// Citywide Stats Helper
function getCitywideStats(period) {
  let total = 0, trash = 0, rec = 0;
  MAP_DATA.wards.features.forEach(f => {
    const m = period === '30d' ? f.properties.metrics_30d : f.properties.metrics_180d;
    total += (m ? m.total : f.properties.total) || 0;
    trash += (m ? m.trash : f.properties.trash) || 0;
    rec += (m ? m.recycling : f.properties.recycling) || 0;
  });
  return { total, trash, rec };
}

function setStreamTileStyles(isGeoMode) {
  const trashEl = document.getElementById('insp-stat-trash');
  const recEl = document.getElementById('insp-stat-rec');
  if (trashEl) trashEl.classList.toggle('kw-trash', !!isGeoMode);
  if (recEl) recEl.classList.toggle('kw-recycle', !!isGeoMode);
}

// Selection Handling
function selectHierarchy(smdId) {
  if (!MAP_DATA || !smdLayer) return;
  clearRouteSelection();
  let targetLayer = null;
  smdLayer.eachLayer(l => {
    if (l.feature.properties.smd_id === smdId) targetLayer = l;
  });
  if (!targetLayer) return;

  const p = targetLayer.feature.properties;
  selectedSmdId = p.smd_id;
  selectedAncId = p.anc_id;
  selectedWardNum = p.ward;

  updateDropdowns(selectedWardNum, selectedAncId, selectedSmdId);
  updateWardMask();
  smdLayer.setStyle(smdStyle);
  if (wardLayer) wardLayer.setStyle(wardStyle);

  targetLayer.bringToFront();
  map.fitBounds(targetLayer.getBounds(), { maxZoom: 16, padding: [60, 60], animate: true, duration: 0.55 });

  updateInspectorSMD(p, targetLayer.getBounds().getCenter());
  collapseMobileControlPanel();
}

function selectWard(wNum) {
  if (!MAP_DATA) return;
  clearRouteSelection();
  selectedWardNum = wNum ? parseInt(wNum, 10) : null;
  selectedSmdId = null;
  selectedAncId = null;

  if (!selectedWardNum) {
    resetToCitywide();
    return;
  }

  updateDropdowns(selectedWardNum, null, null);
  updateWardMask();
  smdLayer.setStyle(smdStyle);
  if (wardLayer) wardLayer.setStyle(wardStyle);

  const wardFeat = MAP_DATA.wards.features.find(f => f.properties.ward === selectedWardNum);
  if (wardFeat) {
    const b = wardBoundsByNum[selectedWardNum];
    if (b) map.fitBounds(b, { padding: [30, 30], animate: true, duration: 0.55 });
    updateInspectorWard(wardFeat.properties);
  }
  collapseMobileControlPanel();
}

function selectANC(ancId) {
  if (!MAP_DATA) return;
  clearRouteSelection();
  selectedAncId = ancId;
  selectedSmdId = null;

  const smdsInAnc = MAP_DATA.smds.features.filter(f => f.properties.anc_id === ancId);
  const ancWards = Array.from(new Set(smdsInAnc.map(f => f.properties.ward).filter(w => w != null)));
  if (!(selectedWardNum && ancWards.includes(selectedWardNum)) && ancWards.length > 0) {
    selectedWardNum = ancWards[0];
  }

  updateDropdowns(selectedWardNum, selectedAncId, null);
  updateWardMask();
  smdLayer.setStyle(smdStyle);
  if (wardLayer) wardLayer.setStyle(wardStyle);

  const b = ancBoundsById[ancId];
  if (b) {
    map.fitBounds(b, { padding: [40, 40], animate: true, duration: 0.55 });
  }
  updateInspectorANC(ancId);
  collapseMobileControlPanel();
}

function resetToCitywide() {
  if (!MAP_DATA) return;
  clearRouteSelection();
  selectedWardNum = null;
  selectedAncId = null;
  selectedSmdId = null;

  updateDropdowns(null, null, null);
  const searchEl = document.getElementById('smd-search');
  if (searchEl) searchEl.value = '';
  updateWardMask();
  if (smdLayer) smdLayer.setStyle(smdStyle);
  if (wardLayer) wardLayer.setStyle(wardStyle);

  map.setView([38.8938, -77.0145], 12, { animate: true });
  updateInspectorCitywide();
}

function updateDropdowns(wardVal, ancVal, smdVal) {
  if (!MAP_DATA) return;
  const wSel = document.getElementById('ward-select');
  const aSel = document.getElementById('anc-select');
  const sSel = document.getElementById('smd-select');
  if (!wSel || !aSel || !sSel) return;

  wSel.value = wardVal ? String(wardVal) : 'all';

  if (!wardVal) {
    aSel.innerHTML = '<option value="all">&mdash; Select Ward First &mdash;</option>';
    aSel.disabled = true;
    sSel.innerHTML = '<option value="all">&mdash; Select ANC First &mdash;</option>';
    sSel.disabled = true;
    return;
  }

  // Populate ANCs
  const ancsInWard = Array.from(new Set(
    MAP_DATA.smds.features
      .filter(f => f.properties.ward === parseInt(wardVal, 10))
      .map(f => f.properties.anc_id)
  )).sort(compareAnc);

  aSel.disabled = false;
  aSel.innerHTML = `<option value="all">All ANCs in Ward ${escapeHtml(wardVal)}</option>` +
    ancsInWard.map(a => `<option value="${escapeHtml(a)}">ANC ${escapeHtml(a)}</option>`).join('');
  aSel.value = ancVal || 'all';

  if (!ancVal || ancVal === 'all') {
    sSel.innerHTML = '<option value="all">&mdash; Select ANC First &mdash;</option>';
    sSel.disabled = true;
    return;
  }

  // Populate SMDs
  const smdFeaturesInAnc = MAP_DATA.smds.features
    .filter(f => f.properties.anc_id === ancVal)
    .sort((a, b) => compareSmd(a.properties.smd_id, b.properties.smd_id));

  const safeAncVal = escapeHtml(ancVal);
  sSel.disabled = false;
  sSel.innerHTML = `<option value="all">All SMDs in ANC ${safeAncVal}</option>` +
    smdFeaturesInAnc.map(f => {
      const s = escapeHtml(f.properties.smd_id);
      const rep = formatRepName(f.properties.rep_name);
      const repLabel = rep ? ` &bull; ${escapeHtml(rep)}` : '';
      return `<option value="${s}">SMD ${s}${repLabel}</option>`;
    }).join('');
  sSel.value = smdVal || 'all';
}

function handleWardDropdown(val) {
  if (val === 'all') resetToCitywide();
  else selectWard(parseInt(val, 10));
}

function handleAncDropdown(val) {
  if (val === 'all') selectWard(selectedWardNum);
  else selectANC(val);
}

function handleSmdDropdown(val) {
  if (val === 'all') selectANC(selectedAncId);
  else selectHierarchy(val);
}

let _searchTimer = null;
function handleSearch(query) {
  if (_searchTimer) clearTimeout(_searchTimer);
  _searchTimer = setTimeout(() => _runSearch(query), 200);
}

function _runSearch(query) {
  if (!MAP_DATA) return;
  const q = (query || '').trim().toUpperCase();
  if (!q) return;

  const exactSMD = MAP_DATA.smds.features.find(f => f.properties.smd_id === q);
  if (exactSMD) {
    selectHierarchy(exactSMD.properties.smd_id);
    return;
  }

  const exactANC = MAP_DATA.smds.features.find(f => f.properties.anc_id === q);
  if (exactANC) {
    selectANC(exactANC.properties.anc_id);
    return;
  }

  if (['1','2','3','4','5','6','7','8'].includes(q)) {
    selectWard(parseInt(q, 10));
    return;
  }

  const wardMatch = q.match(/^WARD\s*([1-8])$/);
  if (wardMatch) {
    selectWard(parseInt(wardMatch[1], 10));
    return;
  }

  // Exact Route Search Support routed cleanly through setRouteStream
  if (recycleRoutesLayer) {
    let match = null;
    recycleRoutesLayer.eachLayer(l => {
      const r = (l.feature.properties.route || '').toUpperCase();
      if (r === q || r === 'R' + q) match = l;
    });
    if (match) {
      if (activeRouteLayerStream !== 'Recycling') setRouteStream('Recycling');
      selectRoute(match.feature, match, 'Recycling');
      return;
    }
  }

  if (trashRoutesLayer) {
    let match = null;
    trashRoutesLayer.eachLayer(l => {
      const r = (l.feature.properties.route_area || l.feature.properties.route || '').toUpperCase();
      if (r === q) match = l;
    });
    if (match) {
      if (activeRouteLayerStream !== 'Trash') setRouteStream('Trash');
      selectRoute(match.feature, match, 'Trash');
    }
  }
}

function updateInspectorCitywide() {
  const stats = getCitywideStats(currentPeriod);
  setStreamTileStyles(true);

  setElText('insp-title', 'District of Columbia');
  setElText('insp-sub', 'Citywide Performance Summary');
  setElHtml('insp-lbl-1', '<span class="kw-combined">Combined</span> Requests');
  setElText('insp-stat-total', stats.total.toLocaleString());

  const tileTotal = document.getElementById('insp-tile-total');
  const tileShare = document.getElementById('insp-tile-share');
  if (tileTotal) tileTotal.style.gridColumn = 'span 2';
  if (tileShare) tileShare.style.display = 'none';

  setElText('insp-lbl-2', 'Percent of Citywide Requests');
  setElText('insp-stat-share', '100%');
  setElHtml('insp-lbl-3', '<span class="kw-trash">Trash</span> (S0441)');
  setElText('insp-stat-trash', stats.trash.toLocaleString());
  setElHtml('insp-lbl-4', '<span class="kw-recycle">Recycling</span> (S0321)');
  setElText('insp-stat-rec', stats.rec.toLocaleString());
  const periodLabel = currentPeriod === '30d' ? 'past 30 days' : 'past 180 days';
  setElText('insp-details', `Evaluating ${stats.total.toLocaleString()} 311 missed collection service requests across all 8 Wards, 46 ANCs, and 345 Single Member Districts over the ${periodLabel}.`);
  const rBox = document.getElementById('insp-route-box');
  if (rBox) rBox.style.display = 'none';
}

function updateInspectorWard(p) {
  const periodLabel = currentPeriod === '30d' ? 'past 30 days' : 'past 180 days';
  const m = currentPeriod === '30d' ? p.metrics_30d : p.metrics_180d;
  const total = m ? m.total : p.total;
  const trash = m ? m.trash : p.trash;
  const rec = m ? m.recycling : p.recycling;
  const cityTot = getCitywideStats(currentPeriod).total;
  const share = cityTot > 0 ? (total / cityTot * 100).toFixed(1) : '0.0';
  setStreamTileStyles(true);

  setElText('insp-title', `Ward ${p.ward}`);
  setElText('insp-sub', `Councilmember: ${p.councilmember || WARD_COUNCIL[p.ward] || 'DC Council'}`);
  setElHtml('insp-lbl-1', '<span class="kw-combined">Combined</span> Requests');
  setElText('insp-stat-total', total.toLocaleString());

  const tileTotal = document.getElementById('insp-tile-total');
  const tileShare = document.getElementById('insp-tile-share');
  if (tileTotal) tileTotal.style.gridColumn = '';
  if (tileShare) tileShare.style.display = 'block';

  setElText('insp-lbl-2', 'Percent of Citywide Requests');
  setElText('insp-stat-share', `${share}%`);
  setElHtml('insp-lbl-3', '<span class="kw-trash">Trash</span> (S0441)');
  setElText('insp-stat-trash', trash.toLocaleString());
  setElHtml('insp-lbl-4', '<span class="kw-recycle">Recycling</span> (S0321)');
  setElText('insp-stat-rec', rec.toLocaleString());
  setElText('insp-details', `Ward ${p.ward} accounts for ${total.toLocaleString()} missed collections (${share}% of citywide volume) over the ${periodLabel}.`);
  const rBox = document.getElementById('insp-route-box');
  if (rBox) rBox.style.display = 'none';
  ensureMobileInspectorOpen();
}

function updateInspectorANC(ancId) {
  const periodLabel = currentPeriod === '30d' ? 'past 30 days' : 'past 180 days';
  const smdsInAnc = MAP_DATA.smds.features.filter(f => f.properties.anc_id === ancId);
  let total = 0, trash = 0, rec = 0;
  smdsInAnc.forEach(f => {
    const m = currentPeriod === '30d' ? f.properties.metrics_30d : f.properties.metrics_180d;
    total += (m ? m.total : f.properties.total) || 0;
    trash += (m ? m.trash : f.properties.trash) || 0;
    rec += (m ? m.recycling : f.properties.recycling) || 0;
  });
  const ancWards = Array.from(new Set(smdsInAnc.map(f => f.properties.ward).filter(w => w != null))).sort((a, b) => a - b);
  const wardLabel = ancWards.length > 1 ? `Wards ${ancWards.join(' & ')}` : `Ward ${ancWards[0] || ''}`;
  const cityTot = getCitywideStats(currentPeriod).total;
  const share = cityTot > 0 ? (total / cityTot * 100).toFixed(1) : '0.0';
  setStreamTileStyles(true);

  setElText('insp-title', `ANC ${ancId}`);
  setElText('insp-sub', `${wardLabel} \u2022 ${smdsInAnc.length} Single Member Districts`);
  setElHtml('insp-lbl-1', '<span class="kw-combined">Combined</span> Requests');
  setElText('insp-stat-total', total.toLocaleString());

  const tileTotal = document.getElementById('insp-tile-total');
  const tileShare = document.getElementById('insp-tile-share');
  if (tileTotal) tileTotal.style.gridColumn = '';
  if (tileShare) tileShare.style.display = 'block';

  setElText('insp-lbl-2', 'Percent of Citywide Requests');
  setElText('insp-stat-share', `${share}%`);
  setElHtml('insp-lbl-3', '<span class="kw-trash">Trash</span> (S0441)');
  setElText('insp-stat-trash', trash.toLocaleString());
  setElHtml('insp-lbl-4', '<span class="kw-recycle">Recycling</span> (S0321)');
  setElText('insp-stat-rec', rec.toLocaleString());
  setElText('insp-details', `ANC ${ancId} contains ${smdsInAnc.length} Single Member Districts with ${total.toLocaleString()} missed requests over the ${periodLabel}.`);
  const rBox = document.getElementById('insp-route-box');
  if (rBox) rBox.style.display = 'none';
  ensureMobileInspectorOpen();
}

function updateInspectorSMD(p) {
  const periodLabel = currentPeriod === '30d' ? 'past 30 days' : 'past 180 days';
  const m = currentPeriod === '30d' ? p.metrics_30d : p.metrics_180d;
  const total = m ? m.total : p.total;
  const trash = m ? m.trash : p.trash;
  const rec = m ? m.recycling : p.recycling;
  const wardShare = m ? m.ward_share_pct : (p.ward_share_pct || 0);
  const rep = formatRepName(p.rep_name || '');
  setStreamTileStyles(true);

  setElText('insp-title', `SMD ${p.smd_id}`);
  if (!rep || rep === 'Vacant') {
    setElHtml('insp-sub', 'Commissioner: <span class="kw-vacant">Vacant</span> <a href="https://51st.news/what-are-washington-dc-advisory-neighborhood-commissions-anc/" target="_blank" rel="noopener" class="vacant-link" onclick="event.stopPropagation()">(run for ANC!)</a>');
  } else {
    setElText('insp-sub', `Commissioner: ${rep}`);
  }
  setElHtml('insp-lbl-1', '<span class="kw-combined">Combined</span> Requests');
  setElText('insp-stat-total', total.toLocaleString());

  const tileTotal = document.getElementById('insp-tile-total');
  const tileShare = document.getElementById('insp-tile-share');
  if (tileTotal) tileTotal.style.gridColumn = '';
  if (tileShare) tileShare.style.display = 'block';

  setElText('insp-lbl-2', 'Percent of Requests in Ward');
  setElText('insp-stat-share', `${wardShare}%`);
  setElHtml('insp-lbl-3', '<span class="kw-trash">Trash</span> (S0441)');
  setElText('insp-stat-trash', trash.toLocaleString());
  setElHtml('insp-lbl-4', '<span class="kw-recycle">Recycling</span> (S0321)');
  setElText('insp-stat-rec', rec.toLocaleString());
  setElText('insp-details', `SMD ${p.smd_id} represents ${wardShare}% of Ward ${p.ward}'s total missed collections over the ${periodLabel}.`);

  const rBox = document.getElementById('insp-route-box');
  if (rBox) {
    rBox.innerHTML = '';
    rBox.style.display = 'none';
  }
  ensureMobileInspectorOpen();
}

function updateInspectorRoute(p, stream) {
  const rId = stream === 'Trash' ? (p.route_area || p.route) : p.route;
  const key = (stream === 'Trash' ? 'trash_' : 'recycle_') + rId;
  const stats = ROUTE_STATS[key] || {};

  const sched = (stats.schedule && stats.schedule !== 'Unassigned' ? stats.schedule : '') || p.days || p.day || stats.day || 'Scheduled';
  const ward = p.ward || stats.ward || 'Citywide';
  const is30 = currentPeriod === '30d';
  const periodMetrics = is30 ? (stats.metrics_30d || p.metrics_30d || {}) : stats;
  const total = periodMetrics.total != null ? periodMetrics.total : (is30 ? 0 : (p.total || 0));
  const repRate = periodMetrics.repeat_rate != null ? periodMetrics.repeat_rate : (is30 ? 0 : (p.repeat_rate != null ? p.repeat_rate : 0));
  const uniqAddrs = periodMetrics.unique_addrs != null ? periodMetrics.unique_addrs : (is30 ? 0 : (p.unique_addrs || 0));
  const areaSqMi = stats.area_sq_mi || p.area_sq_mi || 0;
  const density = periodMetrics.density != null ? periodMetrics.density : (areaSqMi > 0 ? (total / areaSqMi).toFixed(1) : (is30 ? 0 : (p.density != null ? p.density : 0)));
  const periodText = is30 ? '30 days' : '180 days';

  const typeBadge = '<span style="font-size: 11px; font-weight: 600; color: var(--text-dim); margin-left: 6px;">(Polygon)</span>';
  const isSplit = stats.schedule && stats.schedule.includes(' or ') && p.days && !p.days.includes('/');
  const schedDisplay = isSplit ? (p.days + ' (Route runs ' + stats.schedule + ')') : sched;

  setStreamTileStyles(false);
  setElHtml('insp-title', `<span class="${stream === 'Trash' ? 'kw-trash' : 'kw-recycle'}">${escapeHtml(stream)}</span> Route ${escapeHtml(rId)} ${typeBadge}`);
  setElText('insp-sub', `Collection day: ${schedDisplay} \u2022 ${ward}`);

  const tileTotal = document.getElementById('insp-tile-total');
  const tileShare = document.getElementById('insp-tile-share');
  if (tileTotal) tileTotal.style.gridColumn = '';
  if (tileShare) tileShare.style.display = 'block';

  setElText('insp-lbl-1', 'Total Requests');
  setElText('insp-stat-total', total.toLocaleString());

  setElText('insp-lbl-2', 'Repeat Rate');
  setElText('insp-stat-share', `${repRate}%`);

  setElText('insp-lbl-3', 'Unique Addrs');
  setElText('insp-stat-trash', uniqAddrs.toLocaleString());

  setElText('insp-lbl-4', 'Density');
  setElText('insp-stat-rec', `${density} /sq mi`);

  const nbhDesc = p.neighborhoods || stats.neighborhoods || 'Residential Corridor';
  const ancsDesc = formatSortedAncs(p.ancs || stats.ancs || '');

  setElHtml('insp-details', `<span class="${stream === 'Trash' ? 'kw-trash' : 'kw-recycle'}">${escapeHtml(stream)}</span> Route ${escapeHtml(rId)} covers ${areaSqMi > 0 ? escapeHtml(areaSqMi) + ' sq mi in ' : ''}${escapeHtml(ward)} (${escapeHtml(nbhDesc)}), recording ${total.toLocaleString()} missed collection service requests across ${uniqAddrs.toLocaleString()} unique addresses with a ${escapeHtml(repRate)}% repeat rate over ${periodText}.`);

  const rBox = document.getElementById('insp-route-box');
  if (rBox) {
    rBox.innerHTML = `
      <div style="font-weight: 700; font-size: 11px; margin-bottom: 4px; text-transform: uppercase;">Route Geography &amp; Service:</div>
      <div style="font-size: 11px; color: var(--text-dim);">Neighborhoods: <strong style="color: var(--text-main);">${escapeHtml(nbhDesc)}</strong></div>
      ${ancsDesc ? `<div style="font-size: 11px; color: var(--text-dim); margin-top: 2px;">ANCs: <strong style="color: var(--text-main);">${escapeHtml(ancsDesc)}</strong></div>` : ''}
      ${areaSqMi > 0 ? `<div style="font-size: 11px; color: var(--text-dim); margin-top: 2px;">Area: <strong style="color: var(--text-main);">${escapeHtml(areaSqMi)} sq mi</strong> (${escapeHtml(density)} req/sq mi)</div>` : ''}
    `;
    rBox.style.display = 'block';
  }

  ensureMobileInspectorOpen();
}

function syncMetricButtons() {
  const btns = {
    'btn-total': currentMetric === 'total',
    'btn-trash': currentMetric === 'trash',
    'btn-recycling': currentMetric === 'recycling'
  };
  Object.entries(btns).forEach(([id, active]) => {
    const el = document.getElementById(id);
    if (el) {
      el.classList.toggle('active', active);
      el.setAttribute('aria-pressed', String(active));
    }
  });
}

function setMetric(metric) {
  if (!MAP_DATA) return;
  if (currentMetric === metric) {
    currentMetric = null;
    if (smdLayer && map.hasLayer(smdLayer)) {
      map.removeLayer(smdLayer);
      smdTooltip.close();
    }
  } else {
    currentMetric = metric;
    if (smdLayer && !map.hasLayer(smdLayer)) {
      map.addLayer(smdLayer);
    }
    if (smdLayer) smdLayer.setStyle(smdStyle);
  }
  syncMetricButtons();
  updateLegend();
}

function setPeriod(period) {
  if (!MAP_DATA) return;
  currentPeriod = period;
  const b180 = document.getElementById('btn-period-180d');
  const b30 = document.getElementById('btn-period-30d');
  if (b180) {
    b180.classList.toggle('active', period === '180d');
    b180.setAttribute('aria-pressed', String(period === '180d'));
  }
  if (b30) {
    b30.classList.toggle('active', period === '30d');
    b30.setAttribute('aria-pressed', String(period === '30d'));
  }

  updateLegend();
  if (smdLayer && currentMetric) smdLayer.setStyle(smdStyle);

  // Refresh currently active inspector
  if (selectedRouteId && selectedRouteLayer) {
    updateInspectorRoute(selectedRouteLayer.feature.properties, selectedRouteStream);
  } else if (selectedSmdId) {
    const feat = MAP_DATA.smds.features.find(f => f.properties.smd_id === selectedSmdId);
    if (feat) updateInspectorSMD(feat.properties);
  } else if (selectedAncId) {
    updateInspectorANC(selectedAncId);
  } else if (selectedWardNum) {
    const wFeat = MAP_DATA.wards.features.find(f => f.properties.ward === selectedWardNum);
    if (wFeat) updateInspectorWard(wFeat.properties);
  } else {
    updateInspectorCitywide();
  }
}

function updateLegend() {
  const legendPanel = document.querySelector('.legend-panel');
  if (!currentMetric) {
    if (legendPanel) legendPanel.style.display = 'none';
    return;
  }
  if (legendPanel) legendPanel.style.display = 'block';

  const pal = PALETTES[currentMetric];
  const th = THRESHOLDS[currentPeriod][currentMetric];
  const scaleEl = document.getElementById('legend-scale');
  if (scaleEl && pal) {
    scaleEl.innerHTML = pal.map(c => `<div class="scale-box" style="background: ${c};"></div>`).join('');
  }
  const streamName = currentMetric === 'total' ? '<span class="kw-combined">Combined</span>' : (currentMetric === 'trash' ? '<span class="kw-trash">Trash</span>' : '<span class="kw-recycle">Recycling</span>');
  const periodLabel = currentPeriod === '30d' ? '30 Days' : '180 Days';
  setElHtml('legend-title', `${streamName} Requests (${periodLabel})`);
  const labelsEl = document.getElementById('legend-labels');
  if (labelsEl && th) {
    labelsEl.innerHTML = `
      <span>0</span>
      <span>${th[1]}</span>
      <span>${th[3]}</span>
      <span>${th[th.length - 1]}+</span>
    `;
  }
}

function toggleTheme() {
  const nextTheme = currentTheme === 'dark' ? 'light' : 'dark';
  setTheme(nextTheme);
}

function setTheme(theme) {
  currentTheme = theme;
  document.documentElement.setAttribute('data-theme', theme);
  safeSetStorage('dc_map_theme', theme);
  const themeBtn = document.getElementById('theme-toggle-btn');
  if (themeBtn) {
    themeBtn.innerText = theme === 'dark' ? 'Theme: Dark' : 'Theme: Light';
    themeBtn.setAttribute('aria-pressed', String(theme === 'dark'));
  }

  if (baseTileLayer) {
    baseTileLayer.setUrl(getTileUrl(theme));
  }
  if (smdLayer) smdLayer.setStyle(smdStyle);
  if (wardLayer) wardLayer.setStyle(wardStyle);
  const isDark = theme === 'dark';
  if (trashRoutesLayer) {
    trashRoutesLayer.eachLayer(l => {
      if (selectedRouteLayers.includes(l)) {
        l.setStyle({
          color: isDark ? '#f87171' : '#b91c1c',
          weight: 4.5,
          opacity: 1.0,
          fill: true,
          fillColor: isDark ? 'url(#hatch-trash-dark-hover)' : 'url(#hatch-trash-hover)',
          fillOpacity: 1.0
        });
      } else {
        l.setStyle(getTrashRouteStyle());
      }
    });
  }
  if (recycleRoutesLayer) {
    recycleRoutesLayer.eachLayer(l => {
      if (selectedRouteLayers.includes(l)) {
        l.setStyle({
          color: isDark ? '#4ade80' : '#15803d',
          weight: 4.5,
          opacity: 1.0,
          fill: true,
          fillColor: isDark ? 'url(#hatch-recycle-dark-hover)' : 'url(#hatch-recycle-hover)',
          fillOpacity: 1.0
        });
      } else {
        l.setStyle(getRecycleRouteStyle());
      }
    });
  }
  ensureSelectedRoutesOnTop();
}

let activeRouteLayerStream = null;

function setRouteStream(stream) {
  if (!MAP_DATA) return;
  const btnT = document.getElementById('btn-route-trash');
  const btnR = document.getElementById('btn-route-recycle');
  if (activeRouteLayerStream === stream) {
    activeRouteLayerStream = null;
    if (btnT) { btnT.classList.remove('active'); btnT.setAttribute('aria-pressed', 'false'); }
    if (btnR) { btnR.classList.remove('active'); btnR.setAttribute('aria-pressed', 'false'); }
    if (trashRoutesLayer && map.hasLayer(trashRoutesLayer)) {
      map.removeLayer(trashRoutesLayer);
    }
    if (recycleRoutesLayer && map.hasLayer(recycleRoutesLayer)) {
      map.removeLayer(recycleRoutesLayer);
    }
    if (selectedRouteId && !selectedRouteIsLine) {
      clearRouteSelection();
      updateInspectorCitywide();
    }
    clearRouteHover();
  } else {
    activeRouteLayerStream = stream;
    if (btnT) { btnT.classList.toggle('active', stream === 'Trash'); btnT.setAttribute('aria-pressed', String(stream === 'Trash')); }
    if (btnR) { btnR.classList.toggle('active', stream === 'Recycling'); btnR.setAttribute('aria-pressed', String(stream === 'Recycling')); }

    if (stream === 'Trash') {
      if (recycleRoutesLayer && map.hasLayer(recycleRoutesLayer)) {
        map.removeLayer(recycleRoutesLayer);
      }
      if (selectedRouteStream === 'Recycling' && !selectedRouteIsLine) {
        clearRouteSelection();
        updateInspectorCitywide();
      }
      if (trashRoutesLayer && !map.hasLayer(trashRoutesLayer)) {
        map.addLayer(trashRoutesLayer);
        ensureSvgPatterns();
        trashRoutesLayer.setStyle(getTrashRouteStyle());
        ensureSelectedRoutesOnTop();
      }
    } else if (stream === 'Recycling') {
      if (trashRoutesLayer && map.hasLayer(trashRoutesLayer)) {
        map.removeLayer(trashRoutesLayer);
      }
      if (selectedRouteStream === 'Trash' && !selectedRouteIsLine) {
        clearRouteSelection();
        updateInspectorCitywide();
      }
      if (recycleRoutesLayer && !map.hasLayer(recycleRoutesLayer)) {
        map.addLayer(recycleRoutesLayer);
        ensureSvgPatterns();
        recycleRoutesLayer.setStyle(getRecycleRouteStyle());
        ensureSelectedRoutesOnTop();
      }
    }
    clearRouteHover();
  }
}

function resetToDefault() {
  selectedWardNum = null;
  selectedAncId = null;
  selectedSmdId = null;
  clearRouteSelection();

  updateDropdowns(null, null, null);
  const searchEl = document.getElementById('smd-search');
  if (searchEl) searchEl.value = '';

  currentMetric = 'total';
  syncMetricButtons();

  currentPeriod = '180d';
  const b180 = document.getElementById('btn-period-180d');
  const b30 = document.getElementById('btn-period-30d');
  if (b180) { b180.classList.add('active'); b180.setAttribute('aria-pressed', 'true'); }
  if (b30) { b30.classList.remove('active'); b30.setAttribute('aria-pressed', 'false'); }

  if (smdLayer && !map.hasLayer(smdLayer)) map.addLayer(smdLayer);

  activeRouteLayerStream = null;
  const btnRouteTrash = document.getElementById('btn-route-trash');
  const btnRouteRecycle = document.getElementById('btn-route-recycle');
  if (btnRouteTrash) { btnRouteTrash.classList.remove('active'); btnRouteTrash.setAttribute('aria-pressed', 'false'); }
  if (btnRouteRecycle) { btnRouteRecycle.classList.remove('active'); btnRouteRecycle.setAttribute('aria-pressed', 'false'); }
  if (trashRoutesLayer && map.hasLayer(trashRoutesLayer)) map.removeLayer(trashRoutesLayer);
  if (recycleRoutesLayer && map.hasLayer(recycleRoutesLayer)) map.removeLayer(recycleRoutesLayer);

  map.setView([38.8938, -77.0145], 12, { animate: true });
  updateWardMask();
  if (smdLayer) smdLayer.setStyle(smdStyle);
  if (wardLayer) wardLayer.setStyle(wardStyle);

  smdTooltip.close();
  map.closePopup();

  updateLegend();
  updateInspectorCitywide();
  collapseMobileControlPanel();
}

// Static Contextual Exports
function getExportMetadata() {
  const periodLabel = currentPeriod === '30d' ? '30-Day' : '180-Day';
  const streamLabel = currentMetric === 'total' ? 'Combined' : (currentMetric === 'trash' ? 'Trash' : (currentMetric === 'recycling' ? 'Recycling' : 'None'));
  const sanitizeSlug = s => String(s || '').replace(/[^a-zA-Z0-9._-]+/g, '-');

  if (selectedRouteId) {
    return {
      title: `Route Operational Report: ${selectedRouteStream} Route ${selectedRouteId}${selectedRouteType}`,
      subtitle: `Collection Day & Geographic Alignment \u2022 ${periodLabel} Window`,
      metrics: `Active Route: ${selectedRouteStream} Route ${selectedRouteId}${selectedRouteType}`,
      filename: sanitizeSlug(`dc-map-route-${selectedRouteStream.toLowerCase()}-${selectedRouteId}-${currentPeriod}`)
    };
  } else if (selectedSmdId) {
    const feat = MAP_DATA.smds.features.find(f => f.properties.smd_id === selectedSmdId);
    const p = feat ? feat.properties : {};
    const m = currentPeriod === '30d' ? p.metrics_30d : p.metrics_180d;
    const tot = m ? m.total : p.total;
    const tr = m ? m.trash : p.trash;
    const rec = m ? m.recycling : p.recycling;
    const ws = m ? m.ward_share_pct : (p.ward_share_pct || 0);
    return {
      title: `Single Member District Report: SMD ${selectedSmdId}`,
      subtitle: `ANC ${p.anc_id || selectedAncId} \u2022 Ward ${p.ward || selectedWardNum} \u2022 Councilmember: ${WARD_COUNCIL[p.ward] || ''}`,
      metrics: `${periodLabel} Missed Requests: Total: ${tot} | Trash: ${tr} | Recycling: ${rec} (Ward Share: ${ws}%)`,
      filename: sanitizeSlug(`dc-map-smd-${selectedSmdId}-${currentPeriod}`)
    };
  } else if (selectedAncId) {
    const smdsInAnc = MAP_DATA ? MAP_DATA.smds.features.filter(f => f.properties.anc_id === selectedAncId) : [];
    const ancWards = Array.from(new Set(smdsInAnc.map(f => f.properties.ward).filter(w => w != null))).sort((a, b) => a - b);
    const wardSub = ancWards.length > 1 ? `Wards ${ancWards.join(' & ')}` : `Ward ${selectedWardNum || ancWards[0] || ''}`;
    return {
      title: `Advisory Neighborhood Commission Report: ANC ${selectedAncId}`,
      subtitle: wardSub,
      metrics: `Active Metric: ${streamLabel} Missed Collection Requests (${periodLabel})`,
      filename: sanitizeSlug(`dc-map-anc-${selectedAncId}-${currentPeriod}`)
    };
  } else if (selectedWardNum) {
    return {
      title: `Ward Operational Report: Ward ${selectedWardNum}`,
      subtitle: `Councilmember: ${WARD_COUNCIL[selectedWardNum] || ''}`,
      metrics: `Active Metric: ${streamLabel} Missed Collection Requests (${periodLabel})`,
      filename: sanitizeSlug(`dc-map-ward-${selectedWardNum}-${currentPeriod}`)
    };
  } else {
    return {
      title: 'Missed Collections',
      subtitle: `Citywide Spatial Explorer \u2022 ${periodLabel} Window`,
      metrics: `Active Metric: ${streamLabel} Requests across all 8 Wards and 345 SMDs`,
      filename: sanitizeSlug(`dc-map-citywide-${currentPeriod}`)
    };
  }
}

async function captureCleanMapCanvas() {
  const mapEl = document.getElementById('map-interactive');
  const hiddenEls = [];
  document.querySelectorAll('.control-panel, .inspector-panel, .mobile-fab, .leaflet-control-zoom').forEach(el => {
    hiddenEls.push([el, el.style.visibility]);
    el.style.visibility = 'hidden';
  });
  try {
    return await html2canvas(mapEl, {
      useCORS: true,
      allowTaint: false,
      scale: 2.0
    });
  } finally {
    hiddenEls.forEach(([el, prev]) => { el.style.visibility = prev; });
  }
}

async function exportMapPdf() {
  try {
    const meta = getExportMetadata();
    const canvas = await captureCleanMapCanvas();

    const { jsPDF } = window.jspdf;
    const doc = new jsPDF({ orientation: 'landscape', format: 'letter', unit: 'in' });
    const imgData = canvas.toDataURL('image/png');

    doc.setFont('Courier', 'bold');
    doc.setFontSize(15);
    doc.setTextColor(15, 23, 42);
    doc.text(meta.title, 0.5, 0.6);

    doc.setFont('Courier', 'normal');
    doc.setFontSize(10);
    doc.setTextColor(51, 65, 85);
    doc.text(meta.subtitle, 0.5, 0.82);

    doc.setFontSize(9);
    doc.setTextColor(100, 116, 139);
    doc.text(meta.metrics, 0.5, 1.02);
    doc.text(`Generated: ${new Date().toLocaleDateString()} \u2022 Stamen Toner Basemap`, 10.5, 1.02, { align: 'right' });

    const maxW = 10.0;
    const maxH = 6.75;
    const ratio = canvas.width / canvas.height;
    let w = maxW;
    let h = w / ratio;
    if (h > maxH) {
      h = maxH;
      w = h * ratio;
    }
    const x = 0.5 + (maxW - w) / 2;
    doc.addImage(imgData, 'PNG', x, 1.15, w, h);
    doc.save(`${meta.filename}.pdf`);
  } catch (err) {
    console.error('Failed to export map PDF:', err);
    alert('Map PDF export failed: ' + (err.message || 'canvas render error'));
  }
}

async function exportMapPng() {
  try {
    const meta = getExportMetadata();
    const canvas = await captureCleanMapCanvas();
    canvas.toBlob(blob => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${meta.filename}.png`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, 'image/png');
  } catch (err) {
    console.error('Failed to export map PNG:', err);
    alert('Map PNG export failed: ' + (err.message || 'canvas render error'));
  }
}

// Mobile Drawer System (mobile-only, <=768px)
let _openDrawer = null;
let _inspectorSnap = null;

function _setDrawerActive(active) {
  document.body.classList.toggle('drawer-active', active);
}

function _setBackdrop(visible) {
  const el = document.getElementById('drawer-backdrop');
  if (el) el.classList.toggle('is-visible', visible);
}

function _openControlDrawer() {
  if (_openDrawer === 'inspector') _closeInspectorDrawer();
  const cp = document.getElementById('control-panel');
  const fab = document.getElementById('mobile-fab-filters');
  if (cp) cp.classList.add('is-open');
  if (fab) {
    fab.textContent = '\u00d7 Close';
    fab.setAttribute('aria-expanded', 'true');
  }
  _setBackdrop(true);
  _setDrawerActive(true);
  _openDrawer = 'control';
}

function _closeControlDrawer() {
  const cp = document.getElementById('control-panel');
  const fab = document.getElementById('mobile-fab-filters');
  if (cp) cp.classList.remove('is-open');
  if (fab) {
    fab.textContent = '☰ Layers';
    fab.setAttribute('aria-expanded', 'false');
  }
  if (_openDrawer === 'control') {
    _openDrawer = null;
    _setBackdrop(false);
    _setDrawerActive(false);
  }
}

function _openInspectorPeek() {
  if (_openDrawer === 'control') _closeControlDrawer();
  const insp = document.getElementById('inspector-panel');
  if (!insp) return;
  insp.classList.remove('is-expanded');
  insp.classList.add('is-peek');
  _inspectorSnap = 'peek';
  const icon = document.getElementById('insp-toggle-icon');
  if (icon) icon.textContent = '\u25b4';
  _setBackdrop(true);
  _setDrawerActive(true);
  _openDrawer = 'inspector';
}

function _expandInspector() {
  const insp = document.getElementById('inspector-panel');
  if (!insp) return;
  insp.classList.remove('is-peek');
  insp.classList.add('is-expanded');
  _inspectorSnap = 'expanded';
  const icon = document.getElementById('insp-toggle-icon');
  if (icon) icon.textContent = '\u25be';
}

function _closeInspectorDrawer() {
  const insp = document.getElementById('inspector-panel');
  if (!insp) return;
  insp.classList.remove('is-peek', 'is-expanded');
  _inspectorSnap = null;
  const icon = document.getElementById('insp-toggle-icon');
  if (icon) icon.textContent = '\u25b4';
  if (_openDrawer === 'inspector') {
    _openDrawer = null;
    _setBackdrop(false);
    _setDrawerActive(false);
  }
}

function handleInspectorHeaderTap() {
  if (window.innerWidth > 768) return;
  if (_inspectorSnap === 'peek') {
    _expandInspector();
  } else if (_inspectorSnap === 'expanded') {
    _closeInspectorDrawer();
  }
}

function toggleDrawer(type) {
  if (window.innerWidth > 768) return;
  if (type === 'control') {
    if (_openDrawer === 'control') _closeControlDrawer();
    else _openControlDrawer();
  }
}

function closeAllDrawers() {
  if (window.innerWidth > 768) return;
  _closeControlDrawer();
  _closeInspectorDrawer();
  _setBackdrop(false);
  _setDrawerActive(false);
  _openDrawer = null;
}

function ensureMobileInspectorOpen() {
  if (window.innerWidth <= 768) {
    if (_openDrawer === 'control') return;
    _openInspectorPeek();
  }
}

function collapseMobileControlPanel() {
  if (window.innerWidth <= 768) {
    _closeControlDrawer();
  }
}

function initDrawerSwipeToDismiss(panelId, getType) {
  const el = document.getElementById(panelId);
  if (!el) return;
  let startY = 0, dragY = 0, pointerDown = false, dragging = false, activePointerId = null;

  el.addEventListener('pointerdown', function(e) {
    if (window.innerWidth > 768) return;
    if (e.target.closest('a, button, input, select')) return;
    const handle = el.querySelector('.sheet-handle');
    const header = el.querySelector('.mobile-control-header') || el.querySelector('.inspector-header');
    const isHandle = (handle && handle.contains(e.target)) || (header && header.contains(e.target));
    if (!isHandle) return;
    startY = e.clientY;
    dragY = 0;
    pointerDown = true;
    dragging = false;
    activePointerId = e.pointerId;
  });

  el.addEventListener('pointermove', function(e) {
    if (!pointerDown) return;
    const dy = e.clientY - startY;
    if (!dragging) {
      if (Math.abs(dy) <= 6) return;
      dragging = true;
      el.style.transition = 'none';
      try { el.setPointerCapture(activePointerId); } catch (_) {}
    }
    dragY = dy;
    if (dragY > 0) el.style.transform = 'translateY(' + dragY + 'px)';
  });

  function onEnd() {
    pointerDown = false;
    if (!dragging) {
      dragY = 0;
      return;
    }
    dragging = false;
    el.style.transition = '';
    el.style.transform = '';
    const type = getType();
    if (dragY > 90) {
      if (type === 'control') _closeControlDrawer();
      else if (type === 'inspector') _closeInspectorDrawer();
    }
    dragY = 0;
  }

  el.addEventListener('pointerup', onEnd);
  el.addEventListener('pointercancel', onEnd);
}

function initMobileHandling() {
  const cp = document.getElementById('control-panel');
  const insp = document.getElementById('inspector-panel');

  if (cp) {
    L.DomEvent.disableClickPropagation(cp);
    L.DomEvent.disableScrollPropagation(cp);
  }
  if (insp) {
    L.DomEvent.disableClickPropagation(insp);
    L.DomEvent.disableScrollPropagation(insp);
  }

  initDrawerSwipeToDismiss('control-panel', function() { return 'control'; });
  initDrawerSwipeToDismiss('inspector-panel', function() { return 'inspector'; });

  let wasMobile = window.innerWidth <= 768;
  window.addEventListener('resize', function() {
    map.invalidateSize();
    const isMobile = window.innerWidth <= 768;
    if (isMobile !== wasMobile) {
      wasMobile = isMobile;
      if (cp) { cp.classList.remove('is-open'); cp.style.transform = ''; cp.style.maxHeight = ''; }
      if (insp) { insp.classList.remove('is-peek', 'is-expanded'); insp.style.transform = ''; }
      _openDrawer = null;
      _inspectorSnap = null;
      _setBackdrop(false);
      _setDrawerActive(false);
      const fab = document.getElementById('mobile-fab-filters');
      if (fab) {
        fab.textContent = '☰ Layers';
        fab.setAttribute('aria-expanded', 'false');
      }
    }
  });

  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', function() {
      if (window.innerWidth <= 768 && _openDrawer === 'control') {
        const cpEl = document.getElementById('control-panel');
        if (cpEl) {
          const vh = window.visualViewport.height;
          cpEl.style.maxHeight = Math.max(160, Math.floor(vh - 20)) + 'px';
        }
      }
    });
  }

  const searchInput = document.getElementById('smd-search');
  if (searchInput) {
    searchInput.addEventListener('focus', function() {
      if (window.innerWidth <= 768) {
        setTimeout(function() {
          searchInput.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }, 300);
      }
    });
    searchInput.addEventListener('blur', function() {
      if (window.innerWidth <= 768) {
        const cpEl = document.getElementById('control-panel');
        if (cpEl) cpEl.style.maxHeight = '';
      }
    });
  }
}

function initMapData(data) {
  MAP_DATA = data;
  buildRouteSpatialIndex();
  initSMDLayer();
  initWardLayer();
  initTrashRoutesLayer();
  initRecycleRoutesLayer();
  ensureSvgPatterns();
  updateLegend();
  resetToCitywide();

  const loadingEl = document.getElementById('map-loading');
  if (loadingEl) {
    loadingEl.style.opacity = '0';
    setTimeout(() => {
      loadingEl.style.display = 'none';
      map.invalidateSize();
    }, 200);
  }

  window.__MAP_DATA_LOADED = true;
  window.dispatchEvent(new CustomEvent('map-data-loaded'));
}

// Initialization
initMobileHandling();
setTheme(currentTheme);
map.on('layeradd', ensureSelectedRoutesOnTop);
map.on('zoomend', ensureSelectedRoutesOnTop);

fetch('data/dc_map_data_v2.json')
  .then(res => {
    if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`);
    return res.json();
  })
  .then(data => {
    initMapData(data);
  })
  .catch(err => {
    console.error('Failed to load map data:', err);
    const loadingBox = document.getElementById('map-loading-box');
    if (loadingBox) {
      const isFile = window.location.protocol === 'file:';
      loadingBox.innerHTML = `
        <div style="font-weight: 700; font-size: 14px; margin-bottom: 8px; color: var(--trash-color);">Unable to Load Map Data</div>
        <div style="font-size: 12px; color: var(--text-dim); line-height: 1.5; margin-bottom: 12px;">
          ${isFile
            ? 'Browsers restrict asynchronous fetch requests over direct <code>file://</code> URLs. To run locally, start a local server:<br><br><code style="background: var(--bg-surface); padding: 3px 6px; border: 1px solid var(--border);">python3 -m http.server 8000</code><br><br>then open <code style="background: var(--bg-surface); padding: 3px 6px; border: 1px solid var(--border);">http://localhost:8000/map.html</code>.'
            : 'Failed to fetch <code>data/dc_map_data_v2.json</code> (' + escapeHtml(err.message) + ').'}
        </div>
        ${isFile ? '<div style="font-size: 11px; color: var(--text-dim);">Alternatively, view the live hosted map on <a href="https://zacheadams.github.io/dc-missed-collection-analysis/map.html" target="_blank" rel="noopener" style="color: var(--combined-color); text-decoration: underline;">GitHub Pages</a>.</div>' : ''}
      `;
    }
  });
