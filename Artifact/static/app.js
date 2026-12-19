/* NYC Trip Map front end.
 *
 * Two map types:
 *   Area stats - zones/boroughs coloured by a metric (data: /api/stats)
 *   Trip flows - lines between zones/boroughs sized or coloured by trip
 *                count (data: /api/flows)
 *
 * The server returns per-zone (or per zone pair) sums for each service.
 * Service checkboxes, zone/borough roll-ups and all styling are computed
 * here, so only the "Filter trips" settings run a new database query.
 */
'use strict';

const SERVICES = {
  yellow: 'Yellow taxi',
  green: 'Green taxi',
  fhv: 'For-hire vehicle',
  hvfhv: 'High-volume FHV',
};
const PAID = ['yellow', 'green', 'hvfhv'];
const TAXI = ['yellow', 'green'];
const ALL = Object.keys(SERVICES);
const BUSY_DELAY_MS = 1000;

// kind: count | perday | avg (s_/n_) | ratio (s_/d_)
const METRICS = [
  { key: 'trips', group: 'Volume', label: 'Trip count', kind: 'count', fmt: 'int', avail: ALL,
    desc: 'Number of trips.' },
  { key: 'trips_per_day', group: 'Volume', label: 'Trips per day', kind: 'perday', fmt: 'num1', avail: ALL,
    desc: 'Trips divided by the number of days in the date filter.' },

  { key: 'total', group: 'Cost', label: 'Average total cost', kind: 'avg', fmt: 'usd', avail: PAID,
    desc: 'What the rider paid. Taxis: total_amount. High-volume FHV: base fare + tolls + taxes + fees + tip.' },
  { key: 'fare', group: 'Cost', label: 'Average base fare', kind: 'avg', fmt: 'usd', avail: PAID,
    desc: 'Meter fare (taxis) or base passenger fare (high-volume FHV), before fees and tip.' },
  { key: 'cost_per_mile', group: 'Cost', label: 'Cost per mile', kind: 'ratio', fmt: 'usd', avail: PAID,
    desc: 'Total cost divided by distance, summed over trips with both.' },
  { key: 'cost_per_min', group: 'Cost', label: 'Cost per minute', kind: 'ratio', fmt: 'usd', avail: PAID,
    desc: 'Total cost divided by trip duration.' },
  { key: 'tip', group: 'Cost', label: 'Average tip', kind: 'avg', fmt: 'usd', avail: PAID,
    desc: 'Taxi tips are only recorded for card payments, so cash trips show $0.' },
  { key: 'tip_pct', group: 'Cost', label: 'Tip as % of fare', kind: 'ratio', fmt: 'pct', mult: 100, avail: PAID,
    desc: 'Total tips divided by total base fare.' },

  { key: 'tolls', group: 'Fees & surcharges', label: 'Average tolls', kind: 'avg', fmt: 'usd', avail: PAID, desc: 'Bridge and tunnel tolls.' },
  { key: 'congestion', group: 'Fees & surcharges', label: 'Average congestion surcharge', kind: 'avg', fmt: 'usd', avail: PAID,
    desc: 'NY State congestion surcharge for trips touching Manhattan south of 96th St.' },
  { key: 'cbd_fee', group: 'Fees & surcharges', label: 'Average CBD congestion fee', kind: 'avg', fmt: 'usd', avail: PAID,
    desc: 'MTA congestion pricing fee (started January 2025, so $0 for 2024 data).' },
  { key: 'airport_fee', group: 'Fees & surcharges', label: 'Average airport fee', kind: 'avg', fmt: 'usd', avail: PAID, desc: 'Airport pickup / dropoff fee.' },
  { key: 'airport_trip', group: 'Fees & surcharges', label: 'Airport trips', kind: 'avg', fmt: 'pct', mult: 100, avail: PAID,
    desc: 'Share of trips that were charged an airport fee.' },
  { key: 'taxes', group: 'Fees & surcharges', label: 'Average taxes', kind: 'avg', fmt: 'usd', avail: PAID, desc: 'MTA tax + sales tax.' },
  { key: 'other_fees', group: 'Fees & surcharges', label: 'Average other surcharges', kind: 'avg', fmt: 'usd', avail: PAID,
    desc: 'Extra (rush hour / overnight) + improvement surcharge + e-hail fee + Black Car Fund.' },

  { key: 'minutes', group: 'Trip', label: 'Average duration', kind: 'avg', fmt: 'min', avail: ALL,
    desc: 'Dropoff time minus pickup time (from Trip_Point).' },
  { key: 'miles', group: 'Trip', label: 'Average distance', kind: 'avg', fmt: 'mi', avail: PAID,
    desc: 'Trip distance in miles (not reported for ordinary FHV trips).' },
  { key: 'mph', group: 'Trip', label: 'Average speed', kind: 'ratio', fmt: 'mph', mult: 60, avail: PAID,
    desc: 'Total miles divided by total hours: a rough traffic indicator.' },
  { key: 'passengers', group: 'Trip', label: 'Average passengers', kind: 'avg', fmt: 'num2', avail: TAXI,
    desc: 'Driver-entered passenger count (taxis only).' },
  { key: 'wait', group: 'Trip', label: 'Average wait for pickup', kind: 'avg', fmt: 'min', avail: ['hvfhv'],
    desc: 'Minutes from the app request to the pickup (high-volume FHV only).' },

  { key: 'card', group: 'Riders & drivers', label: 'Paid by card', kind: 'avg', fmt: 'pct', mult: 100, avail: TAXI, desc: 'Share of taxi trips paid by credit card.' },
  { key: 'cash', group: 'Riders & drivers', label: 'Paid in cash', kind: 'avg', fmt: 'pct', mult: 100, avail: TAXI, desc: 'Share of taxi trips paid in cash.' },
  { key: 'shared', group: 'Riders & drivers', label: 'Shared rides', kind: 'avg', fmt: 'pct', mult: 100, avail: ['fhv', 'hvfhv'],
    desc: 'Share of for-hire trips where a shared ride was requested or matched.' },
  { key: 'wav', group: 'Riders & drivers', label: 'Wheelchair-accessible requests', kind: 'avg', fmt: 'pct2', mult: 100, avail: ['hvfhv'],
    desc: 'Share of high-volume FHV trips that asked for a wheelchair-accessible vehicle.' },
  { key: 'driver_pay', group: 'Riders & drivers', label: 'Average driver pay', kind: 'avg', fmt: 'usd', avail: ['hvfhv'],
    desc: 'Driver pay including tips (high-volume FHV only).' },
  { key: 'driver_share', group: 'Riders & drivers', label: 'Driver share of rider cost', kind: 'ratio', fmt: 'pct', mult: 100, avail: ['hvfhv'],
    desc: 'Driver pay divided by what the rider paid.' },
];
const METRIC = Object.fromEntries(METRICS.map(m => [m.key, m]));
// Measures an individual trip can be ranked by (see sql/top_trips.sql).
const TOP_METRICS = ['total', 'fare', 'tip', 'tip_pct', 'tolls', 'congestion', 'airport_fee', 'taxes',
  'other_fees', 'minutes', 'miles', 'mph', 'cost_per_mile', 'cost_per_min', 'passengers', 'wait',
  'driver_pay', 'driver_share'];
const TOP_LABELS = { total: 'Total cost', fare: 'Base fare', tip: 'Tip', tip_pct: 'Tip as % of fare',
  tolls: 'Tolls', congestion: 'Congestion surcharge', airport_fee: 'Airport fee', taxes: 'Taxes',
  other_fees: 'Other surcharges', minutes: 'Duration', miles: 'Distance', mph: 'Speed',
  cost_per_mile: 'Cost per mile', cost_per_min: 'Cost per minute', passengers: 'Passengers',
  wait: 'Wait for pickup', driver_pay: 'Driver pay', driver_share: 'Driver share of rider cost' };
const MODES = {
  areas: 'Color each zone or borough by an average or total.',
  flows: 'Lines between areas: busier routes are thicker or brighter.',
  top: 'Dots where the N highest or lowest individual trips start or end.',
  rank: 'Color each zone by its percentile rank among the other zones (SQL window functions).',
};

const PALETTES = {
  ylorrd: { label: 'Yellow → Red', stops: ['#ffffcc', '#ffeda0', '#fed976', '#feb24c', '#fd8d3c', '#fc4e2a', '#e31a1c', '#b10026'] },
  viridis: { label: 'Viridis', stops: ['#440154', '#46327e', '#365c8d', '#277f8e', '#1fa187', '#4ac16d', '#a0da39', '#fde725'] },
  plasma: { label: 'Plasma', stops: ['#0d0887', '#5302a3', '#8b0aa5', '#b83289', '#db5c68', '#f48849', '#febd2a', '#f0f921'] },
  blues: { label: 'Blues', stops: ['#deebf7', '#c6dbef', '#9ecae1', '#6baed6', '#4292c6', '#2171b5', '#08519c', '#08306b'] },
  rdylgn: { label: 'Green → Red', stops: ['#1a9850', '#66bd63', '#a6d96a', '#d9ef8b', '#fee08b', '#fdae61', '#f46d43', '#d73027'] },
  cool: { label: 'Teal → Purple', stops: ['#7fcdbb', '#41b6c4', '#1d91c0', '#225ea8', '#253494', '#3f007d'] },
  magma: { label: 'Magma', stops: ['#000004', '#2c115f', '#721f81', '#b73779', '#f1605d', '#feb078', '#fcfdbf'] },
};

const $ = id => document.getElementById(id);
const state = {
  meta: null, zoneInfo: {},
  stats: { key: null, rows: [], hourly: [] },
  flows: { key: null, rows: [] },
  top: { key: null, rows: [] },
  rank: { key: null, rows: [] },
  selected: null, rankSelected: null,
  settings: {
    mode: 'areas', basemap: true, highlight: true,
    metric: 'total', level: 'zone', point: 'pickup', minTrips: 10,
    services: ALL.slice(), start: '', end: '', hourFrom: 0, hourTo: 23, days: 'all',
    pickupBorough: 'All', dropoffBorough: 'All',
    palette: 'ylorrd', scale: 'linear', clip: true, reverse: false, opacity: 75, ewrInScale: false,
    flow: {
      level: 'borough', dir: 'split', topN: 150, minTrips: 1, loops: true, arrows: true, outlines: true,
      encode: 'width', color: '#d9480f', palette: 'cool', reverse: false, scale: 'sqrt', maxWidth: 14, opacity: 70,
      focus: null, focusDir: 'all', bundle: false, bundleStrength: 85,
    },
    anim: {
      duration: 10, travel: 3, realTimes: true, loop: true, perDot: 'auto', dotSize: 3, trails: true, fadeLines: true,
    },
    rank: {
      metric: 'total', within: 'city', point: 'pickup', minTrips: 10,
      color: 'pct', palette: 'viridis', reverse: false, opacity: 75,
    },
    top: {
      metric: 'total', order: 'top', n: 25, level: 'zone', point: 'pickup', encode: 'size',
      color: '#c2255c', palette: 'ylorrd', reverse: false, maxSize: 18, opacity: 80, outlines: true,
      listOpen: true,
    },
  },
};
const S = () => state.settings;
const F = () => state.settings.flow;
const T = () => state.settings.top;
const A = () => state.settings.anim;
const R = () => state.settings.rank;
const isFlows = () => S().mode === 'flows';
const isTop = () => S().mode === 'top';
const isRank = () => S().mode === 'rank';
const level = () => (isFlows() ? F().level : isTop() ? T().level : isRank() ? 'zone' : S().level);

/* ---------- formatting ---------- */
const nf0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function fmt(metric, v) {
  if (v == null || !isFinite(v)) return '—';
  switch (metric.fmt) {
    case 'int': return nf0.format(v);
    case 'num1': return nf1.format(v);
    case 'num2': return nf2.format(v);
    case 'usd': return '$' + nf2.format(v);
    case 'pct': return nf1.format(v) + '%';
    case 'pct2': return nf2.format(v) + '%';
    case 'min': return nf1.format(v) + ' min';
    case 'mi': return nf2.format(v) + ' mi';
    case 'mph': return nf1.format(v) + ' mph';
    default: return String(v);
  }
}
function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/* ---------- shared area helpers ---------- */
function areaKey(zone, lvl = level()) {
  if (lvl === 'zone') return zone;
  const info = state.zoneInfo[zone];
  return info ? info.borough : null;
}
function areaName(key, lvl = level()) {
  if (lvl === 'borough') return key;
  const z = state.zoneInfo[key];
  return z ? z.name : `Zone ${key}`;
}
function areaSub(key, lvl = level()) {
  if (lvl === 'borough') return 'Borough';
  const z = state.zoneInfo[key];
  if (!z) return '';
  return [z.borough, `zone ${key}`, z.area && z.area !== 'N/A' ? z.area : null].filter(Boolean).join(' · ');
}
function isMappable(key, lvl = level()) {
  return lvl === 'zone' ? state.geoZones.has(key) : state.boroughShapes.some(b => b.properties.borough === key);
}
function daysInFilter() {
  const s = S();
  const start = new Date((s.start || state.meta.date_min) + 'T00:00:00');
  const end = new Date((s.end || state.meta.date_max) + 'T00:00:00');
  let n = 0;
  for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
    const dow = d.getDay();
    if (s.days === 'all' || (s.days === 'weekdays' ? dow >= 1 && dow <= 5 : dow === 0 || dow === 6)) n++;
  }
  return Math.max(n, 1);
}

/* ---------- area stats aggregation ---------- */
function emptyAgg() { return { trips: 0 }; }
function addInto(acc, row) {
  for (const k in row) {
    if (k === 'trips' || k.startsWith('s_') || k.startsWith('n_') || k.startsWith('d_')) {
      acc[k] = (acc[k] || 0) + (row[k] || 0);
    }
  }
}
function valueOf(metric, agg) {
  if (!agg || !agg.trips) return null;
  const mult = metric.mult || 1;
  switch (metric.kind) {
    case 'count': return agg.trips;
    case 'perday': return agg.trips / daysInFilter();
    case 'avg': return agg['n_' + metric.key] ? (agg['s_' + metric.key] / agg['n_' + metric.key]) * mult : null;
    case 'ratio': return agg['d_' + metric.key] ? (agg['s_' + metric.key] / agg['d_' + metric.key]) * mult : null;
  }
  return null;
}
function aggregate(services = S().services) {
  const out = new Map();
  const wanted = new Set(services);
  for (const row of state.stats.rows) {
    if (!wanted.has(row.service)) continue;
    const key = areaKey(row.zone);
    if (key == null) continue;
    if (!out.has(key)) out.set(key, emptyAgg());
    addInto(out.get(key), row);
  }
  return out;
}
function totals(services = S().services, filterKey = null) {
  const acc = emptyAgg();
  const wanted = new Set(services);
  for (const row of state.stats.rows) {
    if (!wanted.has(row.service)) continue;
    if (filterKey != null && areaKey(row.zone) !== filterKey) continue;
    addInto(acc, row);
  }
  return acc;
}

/* ---------- colour helpers ---------- */
function quantileOf(sorted, q) {
  if (!sorted.length) return null;
  const pos = (sorted.length - 1) * q;
  const lo = Math.floor(pos), hi = Math.ceil(pos);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
}
function hexToRgb(h) { const n = parseInt(h.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; }
function interp(stops, t) {
  t = Math.max(0, Math.min(1, t));
  const p = t * (stops.length - 1), i = Math.min(Math.floor(p), stops.length - 2), f = p - i;
  const a = hexToRgb(stops[i]), b = hexToRgb(stops[i + 1]);
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(',')})`;
}
function buildScale(values) {
  const s = S();
  const base = PALETTES[s.palette].stops;
  const stops = s.reverse ? base.slice().reverse() : base;
  const sorted = values.filter(v => v != null && isFinite(v)).sort((a, b) => a - b);
  if (!sorted.length) return { color: () => null, stops, ticks: [], sorted };
  if (s.scale === 'quantile') {
    const rank = v => {
      let lo = 0, hi = sorted.length;
      while (lo < hi) { const mid = (lo + hi) >> 1; if (sorted[mid] < v) lo = mid + 1; else hi = mid; }
      return sorted.length === 1 ? 0.5 : lo / (sorted.length - 1);
    };
    const ticks = [0, 0.25, 0.5, 0.75, 1].map(q => quantileOf(sorted, q));
    return { color: v => interp(stops, rank(v)), stops, ticks, sorted };
  }
  let lo = sorted[0], hi = sorted[sorted.length - 1];
  if (s.clip && sorted.length >= 10) { lo = quantileOf(sorted, 0.05); hi = quantileOf(sorted, 0.95); }
  const span = hi - lo || 1;
  return { color: v => interp(stops, (v - lo) / span), stops, ticks: [lo, lo + span / 2, hi], sorted,
           clipped: s.clip && sorted.length >= 10 };
}
/** Map a trip count to 0..1 using the flow scale (sqrt / linear / log). */
function flowScale(lo, hi) {
  const f = { sqrt: Math.sqrt, linear: x => x, log: x => Math.log(x) }[F().scale] || Math.sqrt;
  const inv = { sqrt: x => x * x, linear: x => x, log: x => Math.exp(x) }[F().scale] || (x => x * x);
  const a = f(Math.max(lo, 1)), b = f(Math.max(hi, 1));
  return {
    t: v => (b === a ? 1 : Math.max(0, Math.min(1, (f(Math.max(v, 1)) - a) / (b - a)))),
    valueAt: t => inv(a + (b - a) * t),
  };
}

/* ---------- map setup ---------- */
let map, zoneLayer, boroughLayer, tileLayer, flowLayer, flowRenderer, topLayer, maskLayer;
const dark = window.matchMedia('(prefers-color-scheme: dark)');
const cssVar = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

function initMap(geojson) {
  map = L.map('map', { zoomControl: true }).setView([40.70, -73.94], 10);
  setTiles();
  dark.addEventListener?.('change', () => { setTiles(); render(); });

  state.geoZones = new Set(geojson.features.map(f => f.properties.zone));
  zoneLayer = L.geoJSON(geojson, { style: styleFeature, onEachFeature: bindFeature });

  // Dissolve zones into boroughs with TopoJSON (shared edges disappear).
  const topo = topojson.topology({ zones: geojson }, 1e6);
  const byBorough = {};
  for (const g of topo.objects.zones.geometries) (byBorough[g.properties.borough] ||= []).push(g);
  state.boroughShapes = Object.entries(byBorough).map(([borough, geoms]) => ({
    type: 'Feature', properties: { borough }, geometry: topojson.merge(topo, geoms),
  }));
  boroughLayer = L.geoJSON({ type: 'FeatureCollection', features: state.boroughShapes },
    { style: styleFeature, onEachFeature: bindFeature });

  // Label points for flow lines: centroid of each area's largest polygon.
  state.centroids = { zone: new Map(), borough: new Map() };
  for (const f of geojson.features) {
    if (!state.centroids.zone.has(f.properties.zone)) state.centroids.zone.set(f.properties.zone, centroidOf(f.geometry));
  }
  for (const f of state.boroughShapes) state.centroids.borough.set(f.properties.borough, centroidOf(f.geometry));
  // Root of the edge-bundling hierarchy: the middle of the five boroughs.
  const mains = [...state.centroids.borough].filter(([b]) => !['EWR', 'Unknown', 'N/A'].includes(b)).map(([, c]) => c);
  state.bundleRoot = L.latLng(mains.reduce((n, c) => n + c.lat, 0) / mains.length, mains.reduce((n, c) => n + c.lng, 0) / mains.length);

  // "Highlight NYC zones": a big shaded rectangle with a hole cut out for every
  // borough polygon, drawn under the zones so everything outside NYC is dimmed.
  map.createPane('maskPane');
  map.getPane('maskPane').style.zIndex = 350;          // above tiles, below zone shapes
  map.getPane('maskPane').style.pointerEvents = 'none';
  const holes = [];
  for (const f of state.boroughShapes) {
    const polys = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
    for (const poly of polys) holes.push(poly[0].map(([lng, lat]) => [lat, lng]));
  }
  const outer = [[30, -90], [30, -55], [52, -55], [52, -90]];
  maskLayer = L.polygon([outer, ...holes], {
    pane: 'maskPane', interactive: false, stroke: false, fillRule: 'evenodd',
  });

  flowRenderer = L.canvas({ padding: 0.5, tolerance: 5 });
  flowLayer = L.layerGroup();
  topLayer = L.layerGroup();
  map.on('zoomend', () => { if (isFlows()) renderFlowLayer(); });
  map.fitBounds(zoneLayer.getBounds(), { padding: [10, 10] });
}
function centroidOf(geometry) {
  const polys = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
  let best = null, bestArea = -1;
  for (const poly of polys) {
    const ring = poly[0];
    let a = 0, cx = 0, cy = 0;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const cross = ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1];
      a += cross; cx += (ring[j][0] + ring[i][0]) * cross; cy += (ring[j][1] + ring[i][1]) * cross;
    }
    if (Math.abs(a) > bestArea && a !== 0) { bestArea = Math.abs(a); best = L.latLng(cy / (3 * a), cx / (3 * a)); }
  }
  return best;
}
function updateMask() {
  if (!maskLayer) return;
  if (!S().highlight) { if (map.hasLayer(maskLayer)) map.removeLayer(maskLayer); return; }
  // Darker veil over a real base map; a softer one over the plain background.
  const style = dark.matches
    ? { fillColor: '#000', fillOpacity: S().basemap ? 0.55 : 0.35 }
    : { fillColor: '#1d2330', fillOpacity: S().basemap ? 0.38 : 0.12 };
  maskLayer.setStyle(style);
  if (!map.hasLayer(maskLayer)) maskLayer.addTo(map);
}
function setTiles() {
  if (tileLayer) { tileLayer.remove(); tileLayer = null; }
  $('mapWrap').classList.toggle('no-basemap', !S().basemap);
  if (!S().basemap) return;
  // Standard OSM tiles (no API key), muted with CSS so the data stands out.
  tileLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · Zones: NYC TLC',
    maxZoom: 19, className: dark.matches ? 'base-tiles dark-tiles' : 'base-tiles',
    crossOrigin: true,   // lets the PNG export read the tile images
  }).addTo(map);
}

/* ---------- PNG export ---------- */
// The export always frames every taxi zone (Newark Airport included) at one
// fixed zoom, so the image has the same size and scale however the map is
// panned. The legend sits in the bottom-right corner (open water south of the
// Rockaways); the frame only grows downward if the legend would cover a zone.
const EXPORT_ZOOM = 11, EXPORT_SCALE = 2, EXPORT_PAD = 24;
const LEGEND_RIGHT = 12, LEGEND_BOTTOM = 22;   // .map-wrap.exporting .legend offsets

function exportFrame() {
  const b = zoneLayer.getBounds();
  const nw = map.project(b.getNorthWest(), EXPORT_ZOOM), se = map.project(b.getSouthEast(), EXPORT_ZOOM);
  const left = nw.x - EXPORT_PAD, top = nw.y - EXPORT_PAD;
  const width = Math.ceil(se.x - nw.x + 2 * EXPORT_PAD);
  let height = Math.ceil(se.y - nw.y + 2 * EXPORT_PAD);
  const lw = $('legend').offsetWidth, lh = $('legend').offsetHeight;
  if (lh) {
    // Lowest zone point inside the legend's column, in frame pixels.
    const x0 = width - LEGEND_RIGHT - lw - 8, x1 = width - LEGEND_RIGHT + 8;
    let lowest = 0;
    zoneLayer.eachLayer(l => {
      for (const ll of l.getLatLngs().flat(Infinity)) {
        const p = map.project(ll, EXPORT_ZOOM);
        if (p.x - left >= x0 && p.x - left <= x1) lowest = Math.max(lowest, p.y - top);
      }
    });
    height = Math.max(height, Math.ceil(lowest + 12 + lh + LEGEND_BOTTOM));
  }
  return { width, height, center: map.unproject(L.point(left + width / 2, top + height / 2), EXPORT_ZOOM) };
}
const nextFrame = () => new Promise(r => requestAnimationFrame(() => r()));
function tilesLoaded(timeoutMs = 10000) {
  if (!tileLayer || !tileLayer.isLoading()) return Promise.resolve();
  return new Promise(resolve => {
    const t = setTimeout(resolve, timeoutMs);
    tileLayer.once('load', () => { clearTimeout(t); resolve(); });
  });
}
function exportName() {
  const s = S();
  const what = isFlows() ? 'flows' : isTop() ? `top-${T().metric}` : s.metric;
  return `nyc-trip-map-${what}-${level()}s-${new Date().toISOString().slice(0, 10)}.png`;
}
let exporting = false;
async function exportPng() {
  if (!map || exporting) return;
  if (!window.htmlToImage) { $('error').textContent = 'PNG export library failed to load (no internet?).'; $('error').hidden = false; return; }
  exporting = true;
  const btn = $('exportPng'), label = btn.textContent;
  btn.disabled = true; btn.textContent = 'Exporting…';
  const wrap = $('mapWrap');
  const before = { center: map.getCenter(), zoom: map.getZoom() };
  document.body.classList.add('exporting');
  wrap.classList.add('exporting');      // moves the legend to the bottom-right first...
  const frame = exportFrame();           // ...so its size is measured in place
  wrap.style.width = frame.width + 'px';
  wrap.style.height = frame.height + 'px';
  try {
    map.invalidateSize({ pan: false });
    map.setView(frame.center, EXPORT_ZOOM, { animate: false });
    if (isFlows()) renderFlowLayer();
    await nextFrame();
    await tilesLoaded();
    await nextFrame(); await nextFrame();
    // Zoom buttons, tooltips, the spinner and the "Leaflet | © OpenStreetMap"
    // credit line are left out of the image.
    const skip = ['busy', 'error', 'leaflet-control-zoom', 'leaflet-control-attribution',
                  'leaflet-tooltip', 'leaflet-popup', 'anim-canvas'];
    const blob = await htmlToImage.toBlob(wrap, {
      width: frame.width, height: frame.height, pixelRatio: EXPORT_SCALE,
      skipFonts: true, backgroundColor: cssVar('--bg'),
      style: { position: 'relative', left: '0', top: '0', margin: '0' },
      filter: node => !(node.classList && skip.some(c => node.classList.contains(c))),
    });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = exportName();
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  } catch (err) {
    $('error').textContent = 'PNG export failed: ' + (err?.message || err);
    $('error').hidden = false;
  } finally {
    wrap.classList.remove('exporting');
    wrap.style.width = wrap.style.height = '';
    document.body.classList.remove('exporting');
    map.invalidateSize({ pan: false });
    map.setView(before.center, before.zoom, { animate: false });
    if (isFlows()) renderFlowLayer();
    btn.disabled = false; btn.textContent = label;
    exporting = false;
  }
}
function featureKey(feature) {
  return level() === 'zone' ? feature.properties.zone : feature.properties.borough;
}
function styleFeature(feature) {
  const key = featureKey(feature);
  if (isRank()) return rankStyle(key);
  if (!isAreasMode()) {
    // Flow and top-trip modes only draw area outlines under their own layer.
    const focused = isFlows() && F().focus === key;
    const show = isFlows() ? F().outlines : T().outlines;
    return {
      color: focused ? cssVar('--accent') : (dark.matches ? 'rgba(255,255,255,.35)' : 'rgba(40,50,70,.35)'),
      weight: focused ? 2.5 : (show ? (level() === 'zone' ? 0.5 : 1.2) : 0),
      opacity: focused || show ? 1 : 0,
      // With "Highlight NYC zones" on, the zones get a light wash so they stand
      // out against the dimmed surroundings.
      fillColor: focused ? cssVar('--accent') : (S().highlight ? (dark.matches ? '#9fb3d1' : '#ffffff') : cssVar('--accent')),
      fillOpacity: focused ? 0.18 : (S().highlight ? (dark.matches ? 0.1 : (S().basemap ? 0.3 : 0.9)) : (S().basemap ? 0 : 0.04)),
    };
  }
  const v = state.view?.values.get(key);
  const fill = v == null ? null : state.view.scale.color(v);
  const selected = state.selected === key;
  const opacity = S().opacity / 100;
  return {
    color: selected ? '#000' : (S().level === 'zone' ? 'rgba(255,255,255,.75)' : '#fff'),
    weight: selected ? 3 : (S().level === 'zone' ? 0.6 : 1.5),
    opacity: 1,
    fillColor: fill || cssVar('--nodata'),
    fillOpacity: fill ? opacity : opacity * 0.6,
  };
}
function bindFeature(feature, layer) {
  layer.on({
    mouseover: e => {
      const key = featureKey(feature);
      const name = level() === 'zone' ? feature.properties.name : feature.properties.borough;
      const sub = areaSub(key);
      let body;
      if (isTop()) {
        const hits = state.topView?.byArea.get(key);
        body = hits
          ? `<div class="tip-val"><b>${hits.trips.length}</b> of the ${nf0.format(state.topView.rows.length)} trips ${T().point === 'pickup' ? 'start' : 'end'} here</div>`
          : `<div class="tip-val">None of the ${T().order === 'top' ? 'highest' : 'lowest'} trips ${T().point === 'pickup' ? 'start' : 'end'} here</div>`;
        if (T().outlines) e.target.setStyle({ weight: 2, opacity: 1, color: cssVar('--accent') });
      } else if (isRank()) {
        e.target.setStyle({ weight: 2.5, color: '#222' });
        e.target.bringToFront();
        body = rankTooltip(key);
      } else if (isFlows()) {
        const t = state.flowView?.areaTotals.get(key) || { out: 0, in: 0 };
        body = `<div class="tip-val">Trips leaving: <b>${nf0.format(t.out)}</b></div>` +
               `<div class="tip-val">Trips arriving: <b>${nf0.format(t.in)}</b></div>` +
               `<div class="hint">${F().focus === key ? 'Click to show all flows' : 'Click to focus on this area'}</div>`;
        if (F().outlines || F().focus === key) e.target.setStyle({ weight: 2, opacity: 1, color: cssVar('--accent') });
      } else {
        e.target.setStyle({ weight: 2.5, color: '#222' });
        e.target.bringToFront();
        const m = METRIC[S().metric];
        const agg = state.view?.aggs.get(key);
        const note = agg && agg.trips < S().minTrips ? ' (below minimum)' : '';
        body = `<div class="tip-val">${escapeHtml(m.label)}: <b>${fmt(m, state.view?.values.get(key))}</b></div>` +
               `<div class="tip-val">Trips: ${nf0.format(agg?.trips || 0)}${note}</div>`;
      }
      layer.bindTooltip(`<div class="tip-name">${escapeHtml(name)}</div><div>${escapeHtml(sub)}</div>${body}`,
        { sticky: true, direction: 'top', offset: [0, -6] }).openTooltip(e.latlng);
    },
    mouseout: e => {
      e.target.setStyle(styleFeature(feature));
      if (isAreasMode() && state.selected === featureKey(feature)) e.target.bringToFront();
      if (isRank() && state.rankSelected === featureKey(feature)) e.target.bringToFront();
    },
    click: () => {
      if (isFlows()) setFocus(featureKey(feature));
      else if (isAreasMode()) select(featureKey(feature));
      else if (isRank()) rankSelect(featureKey(feature));
    },
  });
}
function isAreasMode() { return S().mode === 'areas'; }
function activeAreaLayer() { return level() === 'zone' ? zoneLayer : boroughLayer; }
function showAreaLayer() {
  const want = activeAreaLayer(), other = want === zoneLayer ? boroughLayer : zoneLayer;
  if (map.hasLayer(other)) map.removeLayer(other);
  if (!map.hasLayer(want)) want.addTo(map);
  want.setStyle(styleFeature);
  if (!isAreasMode() && !isRank()) want.bringToBack();
}

/* ---------- area stats mode ---------- */
function select(key, zoom = false) {
  state.selected = state.selected === key && !zoom ? null : key;
  activeAreaLayer().setStyle(styleFeature);
  if (state.selected != null) {
    activeAreaLayer().eachLayer(l => {
      if (featureKey(l.feature) === state.selected) {
        l.bringToFront();
        if (zoom) map.fitBounds(l.getBounds(), { maxZoom: 13, padding: [40, 40] });
      }
    });
  }
  renderStats();
}
function computeView() {
  const s = S(), m = METRIC[s.metric];
  const aggs = aggregate();
  const values = new Map();
  for (const [key, agg] of aggs) {
    if (!isMappable(key) || agg.trips < s.minTrips) continue;
    const v = valueOf(m, agg);
    if (v != null) values.set(key, v);
  }
  // Newark Airport is far outside NYC and its trips are long and pricey, so by
  // default it is coloured (clamped) but does not stretch the colour range.
  const isEwr = key => key === 1 || key === 'EWR';
  const domain = [...values.entries()].filter(([k]) => s.ewrInScale || !isEwr(k)).map(([, v]) => v);
  state.view = { aggs, values, scale: buildScale(domain), metric: m };
}
function renderAreasMode() {
  computeView();
  showAreaLayer();
  renderAreaLegend();
  renderStats();
}
function renderAreaLegend() {
  const { scale, metric } = state.view;
  const s = S();
  const grad = `linear-gradient(to right, ${scale.stops.join(',')})`;
  $('legend').innerHTML =
    `<div class="title">${escapeHtml(metric.label)} · trips ${s.point === 'pickup' ? 'starting' : 'ending'} in each ${s.level}</div>` +
    `<div class="bar" style="background:${grad}"></div><div class="ticks">${scale.ticks.map(t => `<span>${fmt(metric, t)}</span>`).join('')}</div>` +
    `<div class="nodata"><i></i>No data or fewer than ${s.minTrips} trips` +
    `${scale.clipped ? ' · colors clipped to 5th–95th pct.' : ''}${s.scale === 'quantile' ? ' · quantile scale' : ''}</div>`;
}
function renderStats() {
  const s = S(), m = METRIC[s.metric];
  const { values, aggs } = state.view;
  const sel = s.services;
  const usable = sel.filter(x => m.avail.includes(x));

  const svcNames = sel.length ? sel.map(x => SERVICES[x]).join(', ') : 'no services';
  $('statsHead').innerHTML =
    `<p class="stat-title">${escapeHtml(m.label)}</p>` +
    `<p class="stat-sub">${escapeHtml(svcNames)} · trips ${s.point === 'pickup' ? 'starting' : 'ending'} in each ${s.level}` +
    (s.pickupBorough !== 'All' ? ` · only from ${escapeHtml(s.pickupBorough)}` : '') +
    (s.dropoffBorough !== 'All' ? ` · only to ${escapeHtml(s.dropoffBorough)}` : '') + '</p>';
  const hint = $('metricHint');
  hint.textContent = m.desc + (m.avail.length < ALL.length ? ` Available for: ${m.avail.map(x => SERVICES[x]).join(', ')}.` : '');
  hint.classList.toggle('warn', !usable.length);
  if (!usable.length) hint.textContent += ' None of the selected services report this value.';

  const all = totals();
  const overall = valueOf(m, all);
  const entries = [...values.entries()].sort((a, b) => a[1] - b[1]);
  const lo = entries[0], hi = entries[entries.length - 1];
  const median = quantileOf(entries.map(e => e[1]), 0.5);
  const card = (k, v, sub = '') => `<div class="card"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${escapeHtml(sub)}</div></div>`;
  $('cards').innerHTML =
    card('Trips in selection', nf0.format(all.trips), `${nf1.format(all.trips / daysInFilter())} per day`) +
    card('Overall', fmt(m, overall), 'all selected trips combined') +
    card('Lowest ' + s.level, lo ? fmt(m, lo[1]) : '—', lo ? areaName(lo[0]) : '') +
    card('Highest ' + s.level, hi ? fmt(m, hi[1]) : '—', hi ? areaName(hi[0]) : '') +
    card(`Median ${s.level}`, fmt(m, median), `${values.size} ${s.level === 'zone' ? 'zones' : 'boroughs'} colored`) +
    card('Spread', lo && hi ? fmt(m, hi[1] - lo[1]) : '—', 'highest minus lowest');

  const scope = state.selected;
  let rowsHtml = `<tr><th>Service</th><th class="num">Trips</th><th class="num">Share</th><th class="num">${escapeHtml(shortLabel(m))}</th></tr>`;
  const scopeTotal = totals(sel, scope).trips || 1;
  for (const svc of ALL) {
    const t = totals([svc], scope);
    const on = sel.includes(svc);
    const v = m.avail.includes(svc) ? valueOf(m, t) : null;
    rowsHtml += `<tr class="${on ? '' : 'na'}"><td><span class="dot ${svc}" style="display:inline-block;margin-right:6px"></span>${SERVICES[svc]}</td>` +
      `<td class="num">${nf0.format(t.trips)}</td><td class="num">${on ? nf1.format(t.trips / scopeTotal * 100) + '%' : 'off'}</td>` +
      `<td class="num ${v == null ? 'na' : ''}">${m.avail.includes(svc) ? fmt(m, v) : 'n/a'}</td></tr>`;
  }
  $('serviceTable').innerHTML = rowsHtml;

  renderHours(scope);
  renderRanks(entries);
  renderDetail();

  const unmapped = [...aggs.entries()].filter(([k]) => !isMappable(k)).reduce((n, [, a]) => n + a.trips, 0);
  $('unmapped').textContent = unmapped
    ? `${nf0.format(unmapped)} selected trips are in zones with no map shape (Unknown / Outside NYC); they are counted in the totals but not drawn.`
    : '';
}
function shortLabel(m) { return m.label.replace(/^Average /, 'Avg ').replace(/^Trip count$/, 'Trips'); }
function renderRanks(entries) {
  const m = METRIC[S().metric];
  const li = ([k, v]) => `<li data-key="${escapeHtml(String(k))}"><span class="nm">${escapeHtml(areaName(k))}</span><span class="vl">${fmt(m, v)}</span></li>`;
  $('topList').innerHTML = entries.slice(-5).reverse().map(li).join('') || '<li class="na">No data</li>';
  $('bottomList').innerHTML = entries.slice(0, 5).map(li).join('') || '<li class="na">No data</li>';
  for (const el of document.querySelectorAll('.rank li[data-key]')) {
    el.onclick = () => select(S().level === 'zone' ? Number(el.dataset.key) : el.dataset.key, true);
  }
}
function renderHours(scope) {
  const counts = new Array(24).fill(0);
  const wanted = new Set(S().services);
  for (const r of state.stats.hourly) {
    if (!wanted.has(r.service)) continue;
    if (scope != null && areaKey(r.zone) !== scope) continue;
    counts[r.hour] += r.trips;
  }
  const max = Math.max(...counts, 1);
  const W = 300, H = 110, pad = 16, bw = W / 24;
  const { hourFrom, hourTo } = S();
  const inRange = h => (hourFrom <= hourTo ? h >= hourFrom && h <= hourTo : h >= hourFrom || h <= hourTo);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Trips by hour">`;
  counts.forEach((c, h) => {
    const bh = (c / max) * (H - pad - 4);
    svg += `<rect class="${inRange(h) ? '' : 'off'}" x="${h * bw + 1}" y="${H - pad - bh}" width="${bw - 2}" height="${bh}"><title>${h}:00 – ${nf0.format(c)} trips</title></rect>`;
  });
  [0, 6, 12, 18, 23].forEach(h => { svg += `<text x="${h * bw + bw / 2}" y="${H - 3}" text-anchor="middle">${h}</text>`; });
  $('hourChart').innerHTML = svg + '</svg>';
  const peak = counts.indexOf(Math.max(...counts));
  $('hourTitle').textContent = `Trips by pickup hour${scope != null ? ' · ' + areaName(scope) : ''}` +
    (counts.some(Boolean) ? ` (peak ${peak}:00)` : '');
}
function renderDetail() {
  const el = $('detail');
  const key = state.selected;
  if (key == null) { el.hidden = true; return; }
  el.hidden = false;
  const s = S();
  const agg = totals(s.services, key);
  const all = totals();
  let html = `<div class="detail-head"><div><div class="detail-name">${escapeHtml(areaName(key))}</div>` +
    `<div class="detail-boro">${escapeHtml(areaSub(key))}</div></div><button id="clearSel">Clear</button></div>` +
    `<table class="tbl"><tr><th>Measure</th><th class="num">Here</th><th class="num">vs all</th></tr>`;
  let group = '';
  for (const m of METRICS) {
    if (!s.services.some(x => m.avail.includes(x))) continue;
    if (m.group !== group) { group = m.group; html += `<tr class="group"><td colspan="3">${escapeHtml(group)}</td></tr>`; }
    const here = valueOf(m, agg);
    let cmp = '';
    if (m.kind !== 'count' && m.kind !== 'perday') {
      const base = valueOf(m, all);
      if (here != null && base) {
        const d = (here - base) / Math.abs(base) * 100;
        cmp = Math.abs(d) < 0.5 ? '≈' : `<span class="${d > 0 ? 'up' : 'down'}">${d > 0 ? '▲' : '▼'} ${nf0.format(Math.abs(d))}%</span>`;
      }
    } else {
      cmp = all.trips ? nf1.format(agg.trips / all.trips * 100) + '%' : '';
    }
    html += `<tr class="${m.key === s.metric ? 'active' : ''}"><td>${escapeHtml(m.label)}</td><td class="num">${fmt(m, here)}</td><td class="num">${cmp}</td></tr>`;
  }
  el.innerHTML = html + '</table>';
  $('clearSel').onclick = () => select(null);
}

/* ---------- trip flow mode ---------- */
function computeFlows() {
  const f = F();
  const wanted = new Set(S().services);
  const lvl = f.level;
  const pairs = new Map();
  const areaTotals = new Map();
  let allTrips = 0;
  const bump = (key, field, n) => {
    if (!areaTotals.has(key)) areaTotals.set(key, { out: 0, in: 0 });
    areaTotals.get(key)[field] += n;
  };
  for (const [fromZone, toZone, service, trips, sTotal, nTotal, sMin, nMin] of state.flows.rows) {
    if (!wanted.has(service)) continue;
    let a = areaKey(fromZone, lvl), b = areaKey(toZone, lvl);
    if (a == null || b == null) continue;
    allTrips += trips;
    bump(a, 'out', trips); bump(b, 'in', trips);
    let reversed = false;
    if (f.dir === 'both' && a !== b && String(a) > String(b)) { [a, b] = [b, a]; reversed = true; }
    const k = `${a}|${b}`;
    let p = pairs.get(k);
    if (!p) { p = { from: a, to: b, trips: 0, fwd: 0, back: 0, sTotal: 0, nTotal: 0, sMin: 0, nMin: 0 }; pairs.set(k, p); }
    p.trips += trips; p[reversed ? 'back' : 'fwd'] += trips;
    p.sTotal += sTotal || 0; p.nTotal += nTotal || 0; p.sMin += sMin || 0; p.nMin += nMin || 0;
  }

  const focus = f.focus;
  const touches = p => {
    if (focus == null) return true;
    if (f.dir === 'both' || f.focusDir === 'all') return p.from === focus || p.to === focus;
    return f.focusDir === 'out' ? p.from === focus : p.to === focus;
  };
  const centroids = state.centroids[lvl];
  const candidates = [...pairs.values()].filter(p =>
    p.trips >= f.minTrips && touches(p) && centroids.get(p.from) && centroids.get(p.to));
  const lines = candidates.filter(p => p.from !== p.to).sort((x, y) => y.trips - x.trips);
  const shown = lines.slice(0, f.topN);
  // Same-area circles only for areas a drawn line touches (or the focused area),
  // so zone level doesn't get a circle on every one of the 263 zones.
  const ends = new Set(shown.flatMap(p => [p.from, p.to]));
  if (focus != null) ends.add(focus);
  const loops = f.loops
    ? candidates.filter(p => p.from === p.to && ends.has(p.from)).sort((x, y) => y.trips - x.trips)
    : [];
  const shownTrips = shown.reduce((n, p) => n + p.trips, 0) + loops.reduce((n, p) => n + p.trips, 0);
  state.flowView = { shown, loops, totalLines: lines.length, allTrips, shownTrips, areaTotals };
}

/** Points along a curve from a to b (in layer pixels), bending to the right. */
function curve(a, b, bend, steps = 24) {
  const dx = b.x - a.x, dy = b.y - a.y;
  const c = L.point((a.x + b.x) / 2 - dy * bend, (a.y + b.y) / 2 + dx * bend);
  const pts = [];
  for (let i = 0; i <= steps; i++) {
    const t = i / steps, u = 1 - t;
    pts.push(L.point(u * u * a.x + 2 * u * t * c.x + t * t * b.x, u * u * a.y + 2 * u * t * c.y + t * t * b.y));
  }
  return pts;
}
/* Hierarchical edge bundling (Holten 2006). The hierarchy is city -> borough
   -> zone. Each flow follows the tree path between its two areas (zone -> its
   borough -> city centre -> the other borough -> zone; two zones in the same
   borough meet at their borough), smoothed into a B-spline. Strength (beta)
   1 = hug the tree path so flows merge into bundles, 0 = straight line. */
function hierarchyPath(a, b, lvl) {
  const C = state.centroids;
  if (lvl === 'borough') return [C.borough.get(a), state.bundleRoot, C.borough.get(b)];
  const ba = areaKey(a, 'borough'), bb = areaKey(b, 'borough');
  const pa = C.borough.get(ba), pb = C.borough.get(bb);
  if (!pa || !pb) return [C.zone.get(a), C.zone.get(b)];
  if (ba === bb) return [C.zone.get(a), pa, C.zone.get(b)];
  return [C.zone.get(a), pa, state.bundleRoot, pb, C.zone.get(b)];
}
/** Clamped uniform cubic B-spline through control points (layer pixels). */
function bspline(ctrl, perSeg = 10) {
  if (ctrl.length < 3) return ctrl;
  const P = [ctrl[0], ctrl[0], ...ctrl, ctrl[ctrl.length - 1], ctrl[ctrl.length - 1]];
  const out = [];
  for (let i = 0; i + 3 < P.length; i++) {
    const [p0, p1, p2, p3] = [P[i], P[i + 1], P[i + 2], P[i + 3]];
    for (let k = i === 0 ? 0 : 1; k <= perSeg; k++) {
      const t = k / perSeg, t2 = t * t, t3 = t2 * t, u = 1 - t;
      const b0 = u * u * u / 6, b1 = (3 * t3 - 6 * t2 + 4) / 6, b2 = (-3 * t3 + 3 * t2 + 3 * t + 1) / 6, b3 = t3 / 6;
      out.push(L.point(b0 * p0.x + b1 * p1.x + b2 * p2.x + b3 * p3.x, b0 * p0.y + b1 * p1.y + b2 * p2.y + b3 * p3.y));
    }
  }
  return out;
}
/** Move every point `d` px to the right of the direction of travel. */
function shiftRight(pts, d) {
  return pts.map((p, i) => {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1;
    return L.point(p.x - dy / len * d, p.y + dx / len * d);
  });
}
function bundledCurve(from, to, lvl, beta, offset) {
  const ctrl = hierarchyPath(from, to, lvl).map(ll => map.latLngToLayerPoint(ll));
  const n = ctrl.length - 1, p0 = ctrl[0], pn = ctrl[n];
  const pulled = ctrl.map((p, i) => L.point(
    beta * p.x + (1 - beta) * (p0.x + i / n * (pn.x - p0.x)),
    beta * p.y + (1 - beta) * (p0.y + i / n * (pn.y - p0.y))));
  const pts = bspline(pulled);
  return offset ? shiftRight(pts, offset) : pts;
}
function arrowAt(pts, size) {
  // Chevron at 60 % of the curve, pointing towards the destination.
  const i = Math.round((pts.length - 1) * 0.6);
  const p = pts[i], q = pts[Math.min(i + 1, pts.length - 1)], o = pts[Math.max(i - 1, 0)];
  const ang = Math.atan2(q.y - o.y, q.x - o.x);
  const wing = a => L.point(p.x - size * Math.cos(ang + a), p.y - size * Math.sin(ang + a));
  return [wing(0.55), p, wing(-0.55)];
}
function flowStyle() {
  const f = F();
  const flowsPalette = f.reverse ? PALETTES[f.palette].stops.slice().reverse() : PALETTES[f.palette].stops;
  const domain = state.flowView.shown.map(p => p.trips);
  const lo = domain.length ? Math.min(...domain) : 1, hi = domain.length ? Math.max(...domain) : 1;
  const sc = flowScale(lo, hi);
  const useWidth = f.encode !== 'color', useColor = f.encode !== 'width';
  return {
    lo, hi, sc, flowsPalette, useWidth, useColor,
    width: v => (useWidth ? 1 + sc.t(v) * (f.maxWidth - 1) : Math.max(1, f.maxWidth * 0.4)),
    color: v => (useColor ? interp(flowsPalette, sc.t(v)) : f.color),
  };
}
function renderFlowLayer() {
  flowLayer.clearLayers();
  if (!state.flowView) return;
  const f = F();
  const st = flowStyle();
  const centroids = state.centroids[f.level];
  const opacity = f.opacity / 100;
  const bend = f.dir === 'split' ? 0.16 : 0.06;
  const arrow = f.arrows && f.dir === 'split';
  const total = state.flowView.allTrips || 1;
  const tip = p => {
    const arrowSym = f.dir === 'both' ? '↔' : '→';
    let html = `<div class="tip-name">${escapeHtml(areaName(p.from, f.level))} ${arrowSym} ${escapeHtml(areaName(p.to, f.level))}</div>` +
      `<div class="tip-val">Trips: <b>${nf0.format(p.trips)}</b> (${nf1.format(p.trips / total * 100)}% of selected)</div>`;
    if (f.dir === 'both') html += `<div class="tip-val">${nf0.format(p.fwd)} → · ${nf0.format(p.back)} ←</div>`;
    html += `<div class="tip-val">Per day: ${nf1.format(p.trips / daysInFilter())}</div>`;
    if (p.nTotal) html += `<div class="tip-val">Avg cost: $${nf2.format(p.sTotal / p.nTotal)}</div>`;
    if (p.nMin) html += `<div class="tip-val">Avg duration: ${nf1.format(p.sMin / p.nMin)} min</div>`;
    return html;
  };
  const hover = (layer, base) => {
    layer.on('mouseover', () => { layer.setStyle({ opacity: 1, weight: base.weight + 2 }); layer.bringToFront(); });
    layer.on('mouseout', () => layer.setStyle(base));
  };

  // Smallest first so the busiest flows draw on top.
  for (const p of state.flowView.shown.slice().reverse()) {
    const base = { renderer: flowRenderer, color: st.color(p.trips), weight: st.width(p.trips), opacity, lineCap: 'round' };
    let pts;
    if (f.bundle) {
      // Each direction is nudged to its right so A->B and B->A stay apart.
      pts = bundledCurve(p.from, p.to, f.level, f.bundleStrength / 100, f.dir === 'split' ? base.weight / 2 + 1 : 0);
    } else {
      pts = curve(map.latLngToLayerPoint(centroids.get(p.from)), map.latLngToLayerPoint(centroids.get(p.to)), bend);
    }
    const line = L.polyline(pts.map(pt => map.layerPointToLatLng(pt)), base).bindTooltip(tip(p), { sticky: true });
    hover(line, base);
    flowLayer.addLayer(line);
    if (arrow) {
      const size = Math.max(5, base.weight * 1.3 + 3);
      const head = L.polyline(arrowAt(pts, size).map(pt => map.layerPointToLatLng(pt)),
        { ...base, weight: Math.max(1.5, base.weight * 0.6), opacity: Math.min(1, opacity + 0.15), interactive: false });
      flowLayer.addLayer(head);
    }
  }
  // Trips that start and end in the same area: circles at the area centre,
  // sized on their own scale so they don't drown out the lines.
  const loopCounts = state.flowView.loops.map(p => p.trips);
  const loopScale = flowScale(Math.min(...loopCounts, Infinity), Math.max(...loopCounts, 1));
  const maxR = Math.max(6, f.maxWidth * (f.level === 'zone' ? 0.6 : 1.4));
  for (const p of state.flowView.loops.slice().reverse()) {
    const r = 3 + loopScale.t(p.trips) * (maxR - 3);
    const c = st.useColor ? interp(st.flowsPalette, loopScale.t(p.trips)) : f.color;
    const base = { renderer: flowRenderer, radius: r, color: c, weight: 1.5, opacity, fillColor: c, fillOpacity: opacity * 0.25 };
    const circle = L.circleMarker(centroids.get(p.from), base)
      .bindTooltip(`<div class="tip-name">Within ${escapeHtml(areaName(p.from, f.level))}</div>` +
        `<div class="tip-val">Trips: <b>${nf0.format(p.trips)}</b> (${nf1.format(p.trips / total * 100)}% of selected)</div>` +
        (p.nTotal ? `<div class="tip-val">Avg cost: $${nf2.format(p.sTotal / p.nTotal)}</div>` : '') +
        (p.nMin ? `<div class="tip-val">Avg duration: ${nf1.format(p.sMin / p.nMin)} min</div>` : ''), { sticky: true });
    hover(circle, base);
    flowLayer.addLayer(circle);
  }
  if (!map.hasLayer(flowLayer)) flowLayer.addTo(map);
}
function renderFlowLegend() {
  const f = F();
  const st = flowStyle();
  const shown = state.flowView.shown;
  let html = `<div class="title">Trips between ${f.level === 'zone' ? 'zones' : 'boroughs'}` +
    `${f.focus != null ? ' · ' + escapeHtml(areaName(f.focus, f.level)) : ''}</div>`;
  if (!shown.length) {
    $('legend').innerHTML = html + '<div class="hint">No flows match these settings.</div>';
    return;
  }
  const samples = [0, 0.5, 1].map(t => Math.round(st.sc.valueAt(t)));
  if (st.useColor) {
    html += `<div class="bar" style="background:linear-gradient(to right, ${st.flowsPalette.join(',')})"></div>` +
      `<div class="ticks">${samples.map(v => `<span>${nf0.format(v)}</span>`).join('')}</div>`;
  }
  if (st.useWidth) {
    const W = 246, rowH = 22;
    let svg = `<svg viewBox="0 0 ${W} ${rowH * 3}" height="${rowH * 3}">`;
    samples.forEach((v, i) => {
      const y = rowH * i + rowH / 2;
      svg += `<line x1="4" x2="150" y1="${y}" y2="${y}" stroke="${st.color(v)}" stroke-width="${st.width(v)}" stroke-linecap="round" opacity="${f.opacity / 100}"/>` +
        `<text x="162" y="${y + 4}">${nf0.format(v)} trips</text>`;
    });
    html += svg + '</svg>';
  }
  const notes = [`${f.scale === 'sqrt' ? 'Square-root' : f.scale === 'log' ? 'Log' : 'Linear'} scale`];
  if (f.bundle) notes.push(`edge bundling ${f.bundleStrength}% (zone → borough → city)`);
  if (f.dir === 'split') notes.push(f.bundle ? 'each direction keeps to its right' : 'lines bend to the right of travel');
  if (f.loops && state.flowView.loops.length) notes.push('circles = trips within one area');
  html += `<div class="nodata">${notes.join(' · ')}</div>`;
  $('legend').innerHTML = html;
}
function renderFlowSummary() {
  const f = F(), v = state.flowView;
  const pct = v.allTrips ? v.shownTrips / v.allTrips * 100 : 0;
  const arrowSym = f.dir === 'both' ? '↔' : '→';
  const items = v.shown.slice(0, 8).map((p, i) =>
    `<li data-i="${i}">${escapeHtml(areaName(p.from, f.level))} ${arrowSym} ${escapeHtml(areaName(p.to, f.level))} ` +
    `<span class="vl">${nf0.format(p.trips)}</span></li>`).join('');
  $('flowSummary').innerHTML =
    `<div><span class="big">${nf0.format(v.shown.length)}</span> of ${nf0.format(v.totalLines)} flows drawn` +
    `${v.loops.length ? ` + ${nf0.format(v.loops.length)} same-area circles` : ''}</div>` +
    `<div>${nf0.format(v.shownTrips)} trips shown · ${nf1.format(pct)}% of ${nf0.format(v.allTrips)} selected</div>` +
    (items ? `<div><span class="k">Busiest</span><ol>${items}</ol></div>` : '');
  for (const li of $('flowSummary').querySelectorAll('li[data-i]')) {
    li.onclick = () => {
      const p = v.shown[Number(li.dataset.i)];
      const c = state.centroids[f.level];
      map.fitBounds(L.latLngBounds([c.get(p.from), c.get(p.to)]), { padding: [80, 80], maxZoom: 13 });
    };
  }
  // Focus box.
  $('focusBox').hidden = f.focus == null;
  $('focusHint').hidden = f.focus != null;
  if (f.focus != null) $('focusName').textContent = areaName(f.focus, f.level);
  for (const r of document.querySelectorAll('input[name=focusDir]')) r.disabled = f.dir === 'both';
}
function setFocus(key) {
  F().focus = F().focus === key ? null : key;
  syncControls();
  render();
}
function renderFlowsMode() {
  computeFlows();
  showAreaLayer();
  renderFlowLayer();
  renderFlowLegend();
  renderFlowSummary();
  animRefresh();
}

/* ---------- flow animation ---------- */
// Dots travel along the (unbundled) flow curves: one dot per trip, or per N
// trips when there would be too many. Each dot starts at a random moment in
// the animation window, so a line with 20 trips sends 20 dots over e.g. 10 s.
const MAX_DOTS = 5000;
const anim = { playing: false, t: 0, last: 0, raf: 0, lines: [], perDot: 1, totalDots: 0, canvas: null, ctx: null };

function mulberry32(seed) {
  return () => {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
function animCanvas() {
  if (!anim.canvas) {
    anim.canvas = document.createElement('canvas');
    anim.canvas.className = 'anim-canvas';
    $('mapWrap').appendChild(anim.canvas);
    anim.ctx = anim.canvas.getContext('2d');
    map.on('zoomstart', () => { anim.canvas.style.visibility = 'hidden'; });
    map.on('zoomend', () => { anim.canvas.style.visibility = ''; });
    map.on('move zoomend resize viewreset', () => { if (anim.lines.length) { animPaths(); animDraw(true); } });
  }
  const c = anim.canvas, dpr = window.devicePixelRatio || 1;
  const w = c.clientWidth, h = c.clientHeight;
  if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) {
    c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
  }
  anim.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return c;
}
/** Rebuild the dots from the flows currently drawn. */
function animBuild() {
  const a = A(), f = F();
  const lines = (state.flowView?.shown || []).filter(p => p.from !== p.to);
  // In "Combined A<->B" mode a line carries both directions: send dots both ways.
  const groups = [];
  for (const p of lines) {
    if (f.dir === 'both') {
      if (p.fwd) groups.push({ p, reverse: false, trips: p.fwd });
      if (p.back) groups.push({ p, reverse: true, trips: p.back });
    } else groups.push({ p, reverse: false, trips: p.trips });
  }
  const total = groups.reduce((n, g) => n + g.trips, 0);
  anim.perDot = a.perDot === 'auto'
    ? ([1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, 2500].find(k => total / k <= MAX_DOTS) || 5000)
    : a.perDot;
  const st = flowStyle();
  const avg = p => (p.nMin ? p.sMin / p.nMin : null);
  const longest = Math.max(1, ...lines.map(avg).filter(v => v != null));
  const rng = mulberry32(20240401);
  anim.totalDots = 0;
  anim.lines = groups.map(g => {
    // Optionally slower dots on flows whose real trips take longer.
    const ratio = a.realTimes && avg(g.p) != null ? Math.max(0.2, avg(g.p) / longest) : 1;
    const travel = Math.min(a.travel * ratio, a.duration * 0.9);
    const n = Math.max(1, Math.round(g.trips / anim.perDot));
    anim.totalDots += n;
    const starts = Array.from({ length: n }, () => rng() * (a.duration - travel)).sort((x, y) => x - y);
    return { ...g, color: st.color(g.p.trips), travel, starts, path: null };
  });
  animPaths();
}
/** Screen-space curves (same shape as the unbundled lines), measured for even speed. */
function animPaths() {
  if (!anim.lines.length) return;
  animCanvas();
  const f = F(), C = state.centroids[f.level];
  const bend = f.dir === 'split' ? 0.16 : 0.06;
  const cache = new Map();
  for (const ln of anim.lines) {
    const key = ln.p.from + '|' + ln.p.to;
    if (!cache.has(key)) {
      const pts = curve(map.latLngToContainerPoint(C.get(ln.p.from)), map.latLngToContainerPoint(C.get(ln.p.to)), bend, 32);
      const cum = [0];
      for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + pts[i].distanceTo(pts[i - 1]));
      cache.set(key, { pts, cum, total: cum[cum.length - 1] });
    }
    ln.path = cache.get(key);
  }
}
function pointAt(path, d) {
  const { pts, cum } = path;
  let i = 1;
  while (i < cum.length - 1 && cum[i] < d) i++;
  const seg = cum[i] - cum[i - 1] || 1, t = Math.max(0, Math.min(1, (d - cum[i - 1]) / seg));
  return [pts[i - 1].x + (pts[i].x - pts[i - 1].x) * t, pts[i - 1].y + (pts[i].y - pts[i - 1].y) * t];
}
function animDraw(clear) {
  const c = anim.canvas;
  if (!c) { animUi(); return; }
  const ctx = anim.ctx, a = A(), w = c.clientWidth, h = c.clientHeight;
  if (a.trails && anim.playing && !clear) {
    // Fade the previous frame instead of wiping it: leaves short motion trails.
    ctx.globalCompositeOperation = 'destination-out';
    ctx.fillStyle = 'rgba(0,0,0,.3)';
    ctx.fillRect(0, 0, w, h);
    ctx.globalCompositeOperation = 'source-over';
  } else ctx.clearRect(0, 0, w, h);
  let moving = 0, arrived = 0;
  if (anim.t > 0) {
    const r = a.dotSize;
    ctx.lineWidth = 0.8;
    ctx.strokeStyle = dark.matches ? 'rgba(255,255,255,.55)' : 'rgba(20,24,32,.55)';
    for (const ln of anim.lines) {
      if (!ln.path) continue;
      ctx.beginPath();
      let any = false;
      for (const s of ln.starts) {
        const u = (anim.t - s) / ln.travel;
        if (u < 0) break;                       // starts are sorted
        if (u > 1) { arrived++; continue; }
        moving++; any = true;
        const [x, y] = pointAt(ln.path, (ln.reverse ? 1 - u : u) * ln.path.total);
        ctx.moveTo(x + r, y);
        ctx.arc(x, y, r, 0, Math.PI * 2);
      }
      if (any) { ctx.fillStyle = ln.color; ctx.fill(); if (r >= 2) ctx.stroke(); }
    }
  }
  animUi(moving, arrived);
}
function animUi(moving = 0, arrived = 0) {
  const a = A();
  $('animScrub').value = Math.round(anim.t / a.duration * 1000);
  $('animClock').textContent = `${nf1.format(anim.t)} / ${a.duration} s`;
  $('animPlay').textContent = anim.playing ? '❚❚ Pause' : '▶ Play';
  const per = anim.perDot;
  $('animStats').innerHTML = anim.lines.length
    ? `<div><b>${nf0.format(moving)}</b> dots on the road · <b>${nf0.format(arrived)}</b> arrived</div>` +
      `<div>${nf0.format(anim.totalDots)} dots on ${nf0.format(new Set(anim.lines.map(l => l.p)).size)} flows · ` +
      `1 dot = ${per === 1 ? '1 trip' : nf0.format(per) + ' trips'}</div>`
    : '<div>No flows to animate with these settings.</div>';
}
function fadeLines(on) {
  const el = flowRenderer && flowRenderer._container;
  if (el) { el.style.transition = 'opacity .3s'; el.style.opacity = on ? '0.3' : ''; }
}
function tick(now) {
  const a = A();
  anim.t += Math.min(0.1, (now - anim.last) / 1000);
  anim.last = now;
  if (anim.t >= a.duration) {
    if (a.loop) { anim.t = 0; animDraw(true); }
    else { anim.t = a.duration; animPause(); animDraw(true); return; }
  }
  animDraw(false);
  if (anim.playing) anim.raf = requestAnimationFrame(tick);
}
function animPlay() {
  if (!isFlows()) return;
  if (!anim.lines.length) animBuild();
  if (!anim.lines.length) { animUi(); return; }
  if (anim.t >= A().duration) anim.t = 0;
  anim.playing = true;
  anim.last = performance.now();
  fadeLines(A().fadeLines);
  cancelAnimationFrame(anim.raf);
  anim.raf = requestAnimationFrame(tick);
  animUi();
}
function animPause() {
  anim.playing = false;
  cancelAnimationFrame(anim.raf);
  fadeLines(false);
  animUi();
}
function animRestart() { anim.t = 0; animBuild(); animDraw(true); animPlay(); }
function animSeek(t) { anim.t = Math.max(0, Math.min(A().duration, t)); animDraw(true); }
function animStop() {
  animPause();
  anim.t = 0; anim.lines = [];
  if (anim.canvas) anim.ctx.clearRect(0, 0, anim.canvas.width, anim.canvas.height);
}
/** Flows or animation settings changed: rebuild the dots, keeping the clock. */
function animRefresh(rebuild = true) {
  if (!isFlows()) return;
  anim.t = Math.min(anim.t, A().duration);
  if (rebuild) animBuild();
  if (anim.playing) fadeLines(A().fadeLines);
  animDraw(true);
}

/* ---------- top / bottom trips mode ---------- */
function topMetric() { return METRIC[T().metric]; }
function computeTop() {
  const t = T();
  const rows = state.top.rows;  // [trip_id, service, from_zone, to_zone, pickup_time, value], already ranked
  const byArea = new Map();
  let unmapped = 0;
  rows.forEach((r, i) => {
    const zone = t.point === 'pickup' ? r[2] : r[3];
    const key = zone == null ? null : areaKey(zone, t.level);
    if (key == null || !state.centroids[t.level].get(key)) { unmapped++; return; }
    if (!byArea.has(key)) byArea.set(key, { key, trips: [] });
    byArea.get(key).trips.push({ rank: i + 1, row: r });
  });
  state.topView = { rows, byArea, unmapped };
}
function topStyle() {
  const t = T();
  const counts = [...state.topView.byArea.values()].map(a => a.trips.length);
  const hi = Math.max(1, ...counts);
  const stops = t.reverse ? PALETTES[t.palette].stops.slice().reverse() : PALETTES[t.palette].stops;
  const useSize = t.encode !== 'color', useColor = t.encode !== 'size';
  // Trip counts per area are small whole numbers, so a linear scale reads best.
  const frac = n => (hi === 1 ? 1 : (n - 1) / (hi - 1));
  return {
    hi, stops, useSize, useColor,
    radius: n => (useSize ? Math.min(6, t.maxSize) + frac(n) * Math.max(0, t.maxSize - 6) : Math.max(5, t.maxSize * 0.5)),
    color: n => (useColor ? interp(stops, useSize ? 0.35 + 0.65 * frac(n) : 0.1 + 0.9 * frac(n)) : t.color),
  };
}
function renderTopLayer() {
  topLayer.clearLayers();
  const t = T(), m = topMetric();
  const st = topStyle();
  const centroids = state.centroids[t.level];
  const opacity = t.opacity / 100;
  const areas = [...state.topView.byArea.values()].sort((a, b) => a.trips.length - b.trips.length);
  for (const a of areas) {
    const n = a.trips.length;
    const c = st.color(n);
    // Thin contrasting outline so pale gradient colours still show on the base map.
    const edge = dark.matches ? 'rgba(255,255,255,.7)' : 'rgba(20,24,33,.6)';
    const base = { radius: st.radius(n), color: edge, weight: 1, opacity: 1, fillColor: c, fillOpacity: opacity };
    const list = a.trips.slice(0, 6).map(({ rank, row }) =>
      `<div class="tip-val">#${rank} · <b>${fmt(m, row[5])}</b> · ${SERVICES[row[1]]}</div>`).join('');
    const marker = L.circleMarker(centroids.get(a.key), base).bindTooltip(
      `<div class="tip-name">${escapeHtml(areaName(a.key, t.level))}</div>` +
      `<div>${escapeHtml(areaSub(a.key, t.level))}</div>` +
      `<div class="tip-val"><b>${n}</b> of the ${t.order === 'top' ? 'highest' : 'lowest'} ${nf0.format(state.topView.rows.length)} trips ${t.point === 'pickup' ? 'start' : 'end'} here</div>` +
      list + (a.trips.length > 6 ? `<div class="hint">…and ${a.trips.length - 6} more</div>` : ''),
      { direction: 'top', offset: [0, -4] });
    marker.on('mouseover', () => marker.setStyle({ weight: 3, color: cssVar('--text') }));
    marker.on('mouseout', () => marker.setStyle(base));
    topLayer.addLayer(marker);
  }
  if (!map.hasLayer(topLayer)) topLayer.addTo(map);
}
function renderTopLegend() {
  const t = T(), m = topMetric(), st = topStyle();
  const v = state.topView;
  const word = t.order === 'top' ? 'highest' : 'lowest';
  let html = `<div class="title">The ${nf0.format(v.rows.length)} ${word}-${escapeHtml(TOP_LABELS[t.metric].toLowerCase())} trips · ` +
    `dot = ${t.point === 'pickup' ? 'pickup' : 'dropoff'} ${t.level}</div>`;
  if (!v.rows.length) { $('legend').innerHTML = html + '<div class="hint">No trips match these settings.</div>'; return; }
  const samples = [...new Set([1, Math.round((1 + st.hi) / 2), st.hi])];
  const W = 246, rowH = Math.max(24, st.radius(st.hi) * 2 + 6);
  let svg = `<svg viewBox="0 0 ${W} ${rowH}" height="${rowH}">`;
  let x = 6;
  for (const n of samples) {
    const r = st.radius(n);
    svg += `<circle cx="${x + r}" cy="${rowH / 2}" r="${r}" fill="${st.color(n)}" fill-opacity="${t.opacity / 100}" stroke="${st.color(n)}"/>` +
      `<text x="${x + 2 * r + 5}" y="${rowH / 2 + 4}">${n} trip${n === 1 ? '' : 's'}</text>`;
    x += 2 * r + 58;
  }
  html += svg + '</svg>';
  const values = v.rows.map(r => r[5]);
  html += `<div class="nodata">Values from ${fmt(m, Math.min(...values))} to ${fmt(m, Math.max(...values))}` +
    `${v.unmapped ? ` · ${v.unmapped} trips in unknown zones not drawn` : ''}</div>`;
  $('legend').innerHTML = html;
}
function renderTopSummary() {
  const t = T(), m = topMetric(), v = state.topView;
  const avail = m.avail.filter(s => S().services.includes(s));
  $('topMetricHint').textContent = m.desc +
    (m.avail.length < ALL.length ? ` Available for: ${m.avail.map(x => SERVICES[x]).join(', ')}.` : '');
  $('topMetricHint').classList.toggle('warn', !avail.length);
  if (!avail.length) $('topMetricHint').textContent += ' None of the selected services report this value.';
  $('topListTitle').textContent = `${t.order === 'top' ? 'Highest' : 'Lowest'} ${nf0.format(v.rows.length)} trips`;
  if (!v.rows.length) { $('topSummary').innerHTML = '<div class="hint">No trips match these settings.</div>'; return; }
  const shown = v.rows.slice(0, 200);
  const zoneLabel = z => (z == null ? '?' : escapeHtml(state.zoneInfo[z]?.name || `Zone ${z}`));
  const body = shown.map((r, i) =>
    `<tr data-i="${i}"><td class="num">${i + 1}</td><td class="num"><b>${fmt(m, r[5])}</b></td>` +
    `<td>${zoneLabel(r[2])} → ${zoneLabel(r[3])}<div class="sub">${SERVICES[r[1]]} · ${escapeHtml(String(r[4] || '').slice(0, 16))}</div></td></tr>`).join('');
  const busiest = [...v.byArea.values()].sort((a, b) => b.trips.length - a.trips.length)[0];
  $('topSummary').innerHTML =
    `<div>${nf0.format(v.byArea.size)} ${t.level === 'zone' ? 'zones' : 'boroughs'} have a dot` +
    (busiest ? ` · most in <b>${escapeHtml(areaName(busiest.key, t.level))}</b> (${busiest.trips.length})` : '') + '</div>' +
    `<div class="top-scroll"><table class="top-table"><tr><th class="num">#</th><th class="num">${escapeHtml(TOP_LABELS[t.metric])}</th><th>Trip</th></tr>${body}</table></div>` +
    (v.rows.length > shown.length ? `<div class="hint">List shows the first ${shown.length}; all ${nf0.format(v.rows.length)} are on the map.</div>` : '') +
    '<div class="hint">Many trips can share the same value (e.g. a flat toll); ties are broken by trip ID.</div>';
  for (const tr of $('topSummary').querySelectorAll('tr[data-i]')) {
    tr.onclick = () => {
      const r = v.rows[Number(tr.dataset.i)];
      const zone = t.point === 'pickup' ? r[2] : r[3];
      const key = areaKey(zone, t.level);
      const c = key != null && state.centroids[t.level].get(key);
      if (!c) return;
      map.setView(c, Math.max(map.getZoom(), t.level === 'zone' ? 13 : 11));
      topLayer.eachLayer(l => { if (l.getLatLng().equals(c)) l.openTooltip(); });
    };
  }
}
function renderTopMode() {
  computeTop();
  showAreaLayer();
  renderTopLayer();
  renderTopLegend();
  renderTopSummary();
}

/* ---------- zone percentile mode (window functions) ---------- */
// The server ranks the zones in SQL (sql/zone_percentiles.sql, based on
// analytics/a04-cumulative-distribution.sql): PERCENT_RANK, CUME_DIST, RANK and
// NTILE(4) over each zone's average. This mode only draws the result.
const BOROUGH_COLORS = {
  Manhattan: '#e8590c', Brooklyn: '#2b8a3e', Queens: '#1971c2', Bronx: '#9c36b5',
  'Staten Island': '#c2255c', EWR: '#868e96',
};
function ordinal(n) {
  const v = n % 100;
  return n + (v >= 11 && v <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'));
}
// Rounded down, so only the top zone itself reads "100th".
const pctLabel = p => ordinal(Math.floor(p * 100 + 1e-9));
function rankMetric() { return METRIC[R().metric]; }
function rankStops() {
  const r = R(), base = PALETTES[r.palette].stops;
  return r.reverse ? base.slice().reverse() : base;
}
function rankColor(row) {
  const t = R().color === 'quartile' ? (row.quartile - 1) / 3 : row.percentile;
  return interp(rankStops(), t);
}
function peerText(row) {
  return R().within === 'borough' ? `zones in ${row.borough}` : 'NYC zones';
}
function computeRank() {
  const rows = state.rank.rows;
  const byZone = new Map(rows.map(r => [r.taxi_zone, r]));
  const groups = new Map();
  for (const r of rows) {
    const g = R().within === 'borough' ? r.borough : 'NYC';
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push(r);   // rows arrive sorted by zone average within each group
  }
  state.rankView = { rows, byZone, groups };
}
function rankStyle(key) {
  const row = state.rankView?.byZone.get(key);
  const selected = state.rankSelected === key;
  const opacity = R().opacity / 100;
  return {
    color: selected ? '#000' : 'rgba(255,255,255,.75)',
    weight: selected ? 3 : 0.6,
    opacity: 1,
    fillColor: row ? rankColor(row) : cssVar('--nodata'),
    fillOpacity: row ? opacity : opacity * 0.6,
  };
}
function rankTooltip(key) {
  const row = state.rankView?.byZone.get(key), m = rankMetric();
  if (!row) {
    return `<div class="tip-val">Not ranked: fewer than ${R().minTrips} trips with a ${escapeHtml(m.label.toLowerCase())} value</div>`;
  }
  return `<div class="tip-val">${escapeHtml(m.label)}: <b>${fmt(m, row.zone_average)}</b></div>` +
    `<div class="tip-val">${pctLabel(row.percentile)} percentile · #${row.rank_from_top} of ${row.peers} ${escapeHtml(peerText(row))}</div>` +
    `<div class="tip-val">Quartile ${row.quartile} · ${nf0.format(row.trips)} trips</div>`;
}
function rankSelect(key, zoom = false) {
  state.rankSelected = state.rankSelected === key && !zoom ? null : key;
  zoneLayer.setStyle(styleFeature);
  if (state.rankSelected != null) {
    zoneLayer.eachLayer(l => {
      if (l.feature.properties.zone === state.rankSelected) {
        l.bringToFront();
        if (zoom) map.fitBounds(l.getBounds(), { maxZoom: 13, padding: [40, 40] });
      }
    });
  }
  renderRankPanel();
}
function renderRankLegend() {
  const r = R(), m = rankMetric(), stops = rankStops();
  const scope = r.within === 'borough' ? 'zones in the same borough' : 'all NYC zones';
  let html = `<div class="title">${escapeHtml(m.label)} · ${r.color === 'quartile' ? 'quartile' : 'percentile'} among ${scope}</div>`;
  if (r.color === 'quartile') {
    html += '<div class="quartiles">' + [1, 2, 3, 4].map(q =>
      `<span><i style="background:${interp(stops, (q - 1) / 3)}"></i>Q${q}</span>`).join('') + '</div>' +
      '<div class="ticks"><span>lowest 25%</span><span>highest 25%</span></div>';
  } else {
    html += `<div class="bar" style="background:linear-gradient(to right, ${stops.join(',')})"></div>` +
      '<div class="ticks"><span>0th (lowest)</span><span>50th</span><span>100th (highest)</span></div>';
  }
  html += `<div class="nodata"><i></i>Not ranked: fewer than ${r.minTrips} trips or no values</div>`;
  $('legend').innerHTML = html;
}
function renderRankPanel() {
  const r = R(), s = S(), m = rankMetric(), v = state.rankView;
  const rows = v.rows;
  const svcNames = s.services.length ? s.services.map(x => SERVICES[x]).join(', ') : 'no services';
  $('rankHead').innerHTML =
    `<p class="stat-title">Zone percentiles · ${escapeHtml(m.label)}</p>` +
    `<p class="stat-sub">${escapeHtml(svcNames)} · trips ${r.point === 'pickup' ? 'starting' : 'ending'} in each zone · ` +
    `ranked ${r.within === 'borough' ? 'within each borough' : 'against all NYC zones'}` +
    (s.pickupBorough !== 'All' ? ` · only from ${escapeHtml(s.pickupBorough)}` : '') +
    (s.dropoffBorough !== 'All' ? ` · only to ${escapeHtml(s.dropoffBorough)}` : '') + '</p>';
  const usable = s.services.filter(x => m.avail.includes(x));
  const hint = $('rankMetricHint');
  hint.textContent = m.desc + (m.avail.length < ALL.length ? ` Available for: ${m.avail.map(x => SERVICES[x]).join(', ')}.` : '');
  hint.classList.toggle('warn', !usable.length);
  if (!usable.length) hint.textContent += ' None of the selected services report this value.';

  const card = (k, val, sub = '') => `<div class="card"><div class="k">${k}</div><div class="v">${val}</div><div class="s">${escapeHtml(sub)}</div></div>`;
  const sorted = rows.map(x => x.zone_average).sort((a, b) => a - b);
  const trips = rows.reduce((n, x) => n + x.trips, 0);
  const lo = rows.reduce((a, x) => (!a || x.zone_average < a.zone_average ? x : a), null);
  const hi = rows.reduce((a, x) => (!a || x.zone_average > a.zone_average ? x : a), null);
  $('rankCards').innerHTML =
    card('Zones ranked', nf0.format(rows.length), `from ${nf0.format(trips)} trips`) +
    card('Median zone', fmt(m, quantileOf(sorted, 0.5)), '50th percentile') +
    card('Middle half', sorted.length ? `${fmt(m, quantileOf(sorted, 0.25))}–${fmt(m, quantileOf(sorted, 0.75)).replace('$', '')}` : '—', '25th to 75th percentile') +
    card('Range', lo ? `${fmt(m, lo.zone_average)}–${fmt(m, hi.zone_average).replace('$', '')}` : '—', lo ? `${lo.zone_name} to ${hi.zone_name}` : '');

  renderRankDetail();
  renderCdf();
  renderRankTable();
  const P = 'PARTITION BY peer_group';
  $('rankSql').textContent =
    `-- peer_group = ${r.within === 'borough' ? 'the zone\'s borough' : '\'NYC\' (every zone)'}\n` +
    `PERCENT_RANK() OVER (${P} ORDER BY zone_average)\n` +
    `CUME_DIST()    OVER (${P} ORDER BY zone_average)\n` +
    `RANK()         OVER (${P} ORDER BY zone_average DESC)\n` +
    `NTILE(4)       OVER (${P} ORDER BY zone_average)`;
}
function renderRankDetail() {
  const el = $('rankDetail'), key = state.rankSelected;
  if (key == null) { el.hidden = true; return; }
  el.hidden = false;
  const row = state.rankView.byZone.get(key), m = rankMetric();
  let html = `<div class="detail-head"><div><div class="detail-name">${escapeHtml(areaName(key, 'zone'))}</div>` +
    `<div class="detail-boro">${escapeHtml(areaSub(key, 'zone'))}</div></div><button id="rankClear">Clear</button></div>`;
  if (!row) {
    html += `<p class="hint">Not ranked with these settings: fewer than ${R().minTrips} trips with a ${escapeHtml(m.label.toLowerCase())} value.</p>`;
  } else {
    const below = Math.round(row.percentile * 100), atOrBelow = Math.round(row.cume_dist * 100);
    html += '<table class="tbl">' +
      `<tr><td>${escapeHtml(m.label)}</td><td class="num"><b>${fmt(m, row.zone_average)}</b></td></tr>` +
      `<tr><td>PERCENT_RANK</td><td class="num">${nf2.format(row.percentile)} · ${pctLabel(row.percentile)} percentile</td></tr>` +
      `<tr><td>CUME_DIST</td><td class="num">${nf2.format(row.cume_dist)}</td></tr>` +
      `<tr><td>RANK (from highest)</td><td class="num">#${row.rank_from_top} of ${row.peers}</td></tr>` +
      `<tr><td>NTILE(4)</td><td class="num">Quartile ${row.quartile}</td></tr>` +
      `<tr><td>Trips</td><td class="num">${nf0.format(row.trips)}</td></tr></table>` +
      `<p class="hint">Higher than ${below}% of the other ${escapeHtml(peerText(row))}; ${atOrBelow}% are at or below it.</p>`;
  }
  el.innerHTML = html;
  $('rankClear').onclick = () => rankSelect(null);
}
/** Cumulative distribution chart: x = zone average, y = CUME_DIST, one step line per peer group. */
function renderCdf() {
  const v = state.rankView, m = rankMetric(), byBorough = R().within === 'borough';
  $('cdfTitle').textContent = byBorough ? 'Cumulative distribution by borough' : 'Cumulative distribution';
  if (!v.rows.length) { $('cdfChart').innerHTML = '<p class="hint">No zones to rank with these settings.</p>'; $('cdfHint').textContent = ''; return; }
  const W = 320, H = 200, L0 = 34, R0 = 10, T0 = 8, B0 = 22;
  const values = v.rows.map(r => r.zone_average).sort((a, b) => a - b);
  // A few extreme zones (e.g. Newark Airport) would squash everything else, so
  // the x axis stops at the 98th percentile and those zones sit at the edge.
  const xMin = values[0], xMax = values.length > 20 ? quantileOf(values, 0.98) : values[values.length - 1];
  const beyond = values.filter(x => x > xMax).length;
  const span = xMax - xMin || 1;
  const X = val => L0 + (Math.min(val, xMax) - xMin) / span * (W - L0 - R0);
  const Y = p => T0 + (1 - p) * (H - T0 - B0);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Cumulative distribution of zone averages">`;
  for (const p of [0, 0.25, 0.5, 0.75, 1]) {
    svg += `<line class="grid" x1="${L0}" x2="${W - R0}" y1="${Y(p)}" y2="${Y(p)}"/><text x="${L0 - 4}" y="${Y(p) + 3}" text-anchor="end">${p * 100}%</text>`;
  }
  for (let i = 0; i <= 3; i++) {
    const val = xMin + span * i / 3;
    svg += `<text x="${X(val)}" y="${H - 6}" text-anchor="${i === 0 ? 'start' : i === 3 ? 'end' : 'middle'}">${fmt(m, val)}</text>`;
  }
  const sel = state.rankSelected;
  for (const [group, rows] of v.groups) {
    const color = byBorough ? (BOROUGH_COLORS[group] || cssVar('--muted')) : cssVar('--accent');
    // Step line: CUME_DIST jumps at each zone average.
    let d = `M${X(rows[0].zone_average)},${Y(0)}`;
    for (const r of rows) d += `V${Y(r.cume_dist)}H${X(r.zone_average)}`;
    svg += `<path class="cdf-line" d="${d}" stroke="${color}"/>`;
    for (const r of rows) {
      const fill = byBorough ? color : rankColor(r);
      svg += `<circle class="cdf-dot${r.taxi_zone === sel ? ' sel' : ''}" data-zone="${r.taxi_zone}" cx="${X(r.zone_average)}" cy="${Y(r.cume_dist)}" r="${r.taxi_zone === sel ? 5 : 2.6}" fill="${fill}">` +
        `<title>${escapeHtml(r.zone_name)} (${escapeHtml(r.borough)}): ${fmt(m, r.zone_average)} · CUME_DIST ${nf2.format(r.cume_dist)}</title></circle>`;
    }
  }
  const s = sel != null && v.byZone.get(sel);
  if (s) {
    svg += `<line class="cross" x1="${X(s.zone_average)}" x2="${X(s.zone_average)}" y1="${Y(0)}" y2="${Y(s.cume_dist)}"/>` +
      `<line class="cross" x1="${L0}" x2="${X(s.zone_average)}" y1="${Y(s.cume_dist)}" y2="${Y(s.cume_dist)}"/>`;
  }
  $('cdfChart').innerHTML = svg + '</svg>' + (byBorough
    ? '<div class="cdf-key">' + [...v.groups.keys()].map(g => `<span><i style="background:${BOROUGH_COLORS[g] || cssVar('--muted')}"></i>${escapeHtml(g)}</span>`).join('') + '</div>'
    : '');
  $('cdfHint').textContent = 'Each dot is a zone: how far right = its average, how high = its CUME_DIST (share of zones at or below it). Click a dot to select the zone.' +
    (beyond ? ` ${beyond} zone${beyond === 1 ? '' : 's'} above the 98th percentile ${beyond === 1 ? 'is' : 'are'} drawn at the right edge.` : '');
  for (const c of $('cdfChart').querySelectorAll('circle[data-zone]')) c.onclick = () => rankSelect(Number(c.dataset.zone), true);
}
function renderRankTable() {
  const v = state.rankView, m = rankMetric(), byBorough = R().within === 'borough';
  const rows = v.rows.slice().sort((a, b) =>
    (byBorough ? a.borough.localeCompare(b.borough) : 0) || a.rank_from_top - b.rank_from_top || a.taxi_zone - b.taxi_zone);
  if (!rows.length) { $('rankTable').innerHTML = '<p class="hint">No zones to rank with these settings.</p>'; return; }
  const body = rows.map(r =>
    `<tr data-zone="${r.taxi_zone}" class="${r.taxi_zone === state.rankSelected ? 'sel' : ''}"><td class="num">${r.rank_from_top}</td>` +
    `<td>${escapeHtml(r.zone_name)}<div class="sub">${escapeHtml(r.borough)} · ${nf0.format(r.trips)} trips</div></td>` +
    `<td class="num">${fmt(m, r.zone_average)}</td><td class="num">${pctLabel(r.percentile)}</td></tr>`).join('');
  $('rankTable').innerHTML = `<table class="top-table"><tr><th class="num">RANK</th><th>Zone</th>` +
    `<th class="num">${escapeHtml(shortLabel(m))}</th><th class="num">Pct.</th></tr>${body}</table>`;
  for (const tr of $('rankTable').querySelectorAll('tr[data-zone]')) tr.onclick = () => rankSelect(Number(tr.dataset.zone), true);
}
function renderRankMode() {
  computeRank();
  showAreaLayer();
  zoneLayer.setStyle(styleFeature);
  if (state.rankSelected != null) zoneLayer.eachLayer(l => { if (l.feature.properties.zone === state.rankSelected) l.bringToFront(); });
  renderRankLegend();
  renderRankPanel();
}

/* ---------- render dispatcher ---------- */
function render() {
  if (!state.meta || !map) return;
  setModeClass();
  updateMask();
  const data = currentData();
  if (data.key !== filterKey()) return;  // waiting for a query
  if (!isFlows() && map.hasLayer(flowLayer)) { map.removeLayer(flowLayer); animStop(); }
  if (!isTop() && map.hasLayer(topLayer)) map.removeLayer(topLayer);
  if (isFlows()) renderFlowsMode();
  else if (isTop()) renderTopMode();
  else if (isRank()) renderRankMode();
  else renderAreasMode();
  updateServiceCounts();
  renderQueryInfo();
  saveSettings();
}

/** Status line under the settings: query time and how many trips feed the map. */
function renderQueryInfo() {
  const data = currentData();
  if (!data.info) { $('queryInfo').textContent = ''; return; }
  const time = data.info.cached ? 'cached' : `${nf0.format(data.info.ms)} ms`;
  const wanted = new Set(S().services);
  let text;
  if (isRank()) {
    const trips = data.rows.reduce((n, r) => n + r.trips, 0);
    text = `Percentile query: ${time} · ${nf0.format(data.rows.length)} zones ranked from ${nf0.format(trips)} trips ` +
      '(PERCENT_RANK, CUME_DIST, RANK, NTILE in SQL)';
  } else if (isTop()) {
    const t = T();
    text = `Top-trips query: ${time} · ranked ${nf0.format(data.ranked || 0)} trips with a ` +
      `${TOP_LABELS[t.metric].toLowerCase()} value · showing the ${t.order === 'top' ? 'highest' : 'lowest'} ` +
      `${nf0.format(data.rows.length)}`;
  } else {
    const flows = isFlows();
    let all = 0, used = 0;
    for (const r of data.rows) {
      const n = flows ? r[3] : r.trips;
      const svc = flows ? r[2] : r.service;
      all += n;
      if (wanted.has(svc)) used += n;
    }
    text = `${flows ? 'Flow' : 'Area'} query: ${time} · ${nf0.format(used)} trips used` +
      (used !== all ? ` (of ${nf0.format(all)} matching the filters)` : '') +
      (flows ? ' · trips with an unknown pickup or dropoff zone are left out' : '');
  }
  $('queryInfo').textContent = text;
}

function setModeClass() {
  for (const m of Object.keys(MODES)) $('app').classList.toggle('mode-is-' + m, S().mode === m);
}

/* ---------- data loading ---------- */
const ENDPOINTS = { areas: '/api/stats', flows: '/api/flows', top: '/api/top', rank: '/api/percentiles' };
function currentData() { return isFlows() ? state.flows : isTop() ? state.top : isRank() ? state.rank : state.stats; }
function filterParams() {
  const s = S();
  // These names match the :placeholders in the sql/ files.
  const params = new URLSearchParams({
    point: s.point, hour_from: s.hourFrom, hour_to: s.hourTo, days: s.days,
    pickup_borough: s.pickupBorough, dropoff_borough: s.dropoffBorough,
  });
  if (s.start) params.set('start_date', s.start);
  if (s.end) params.set('end_date', s.end);
  if (!isAreasMode()) params.delete('point');
  if (isRank()) {
    // Zones are ranked in SQL, so the services and ranking settings go to the server too.
    const r = R();
    params.set('point', r.point);
    params.set('metric', r.metric);
    params.set('within', r.within);
    params.set('min_trips', r.minTrips);
    params.set('services', s.services.join(','));
  }
  if (isTop()) {
    // Top trips are ranked in SQL, so the service list must go to the server too.
    const t = T();
    params.set('metric', t.metric);
    params.set('sort_order', t.order);
    params.set('row_limit', t.n);
    params.set('services', s.services.join(','));
  }
  return params;
}
function filterKey() {
  return S().mode + '?' + filterParams().toString();
}

let busyTimer = null, active = 0;
function setBusy(on) {
  active += on ? 1 : -1;
  if (active > 0 && !busyTimer && !$('mapWrap').classList.contains('is-busy')) {
    busyTimer = setTimeout(() => { busyTimer = null; if (active > 0) $('mapWrap').classList.add('is-busy'); }, BUSY_DELAY_MS);
  }
  if (active <= 0) {
    active = 0;
    clearTimeout(busyTimer); busyTimer = null;
    $('mapWrap').classList.remove('is-busy');
  }
}

let fetchSeq = 0;
async function loadData() {
  const key = filterKey();
  const mode = S().mode;
  if (currentData().key === key) { render(); return; }
  const seq = ++fetchSeq;
  $('error').hidden = true;
  setBusy(true);
  try {
    const res = await fetch(ENDPOINTS[mode] + '?' + filterParams());
    const body = await res.json();
    if (!res.ok) throw new Error(body.error || res.statusText);
    const info = { cached: body.cached, ms: body.elapsed_ms };
    if (mode === 'flows') state.flows = { key, rows: body.rows, info };
    else if (mode === 'top') state.top = { key, rows: body.rows, info, ranked: body.ranked_trips };
    else if (mode === 'rank') state.rank = { key, rows: body.rows, info };
    else state.stats = { key, rows: body.rows, hourly: body.hourly, info };
    render();
  } catch (err) {
    if (seq !== fetchSeq) return;
    $('error').textContent = 'Could not load trips: ' + err.message;
    $('error').hidden = false;
  } finally {
    setBusy(false);
  }
}
function updateServiceCounts() {
  if (isRank()) {
    // The percentile query returns zones, not services, so there are no per-service counts.
    for (const el of document.querySelectorAll('[data-count]')) el.textContent = '';
    return;
  }
  const counts = Object.fromEntries(ALL.map(s => [s, 0]));
  if (isFlows()) for (const r of state.flows.rows) counts[r[2]] += r[3];
  else if (isTop()) for (const r of state.top.rows) counts[r[1]] += 1;
  else for (const r of state.stats.rows) counts[r.service] += r.trips;
  for (const svc of ALL) {
    const el = document.querySelector(`[data-count="${svc}"]`);
    if (el) el.textContent = nf0.format(counts[svc]);
  }
}

/* ---------- settings UI ---------- */
function saveSettings() {
  try { localStorage.setItem('nycTripMap', JSON.stringify(state.settings)); } catch { /* storage unavailable */ }
}
function loadSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem('nycTripMap') || 'null');
    if (saved && typeof saved === 'object') {
      const flow = { ...state.settings.flow, ...(saved.flow || {}) };
      const top = { ...state.settings.top, ...(saved.top || {}) };
      const anim = { ...state.settings.anim, ...(saved.anim || {}) };
      const rank = { ...state.settings.rank, ...(saved.rank || {}) };
      Object.assign(state.settings, saved, { flow, top, anim, rank });
    }
  } catch { /* ignore */ }
  const s = S();
  if (!METRIC[s.metric]) s.metric = 'total';
  if (!PALETTES[s.palette]) s.palette = 'ylorrd';
  if (!PALETTES[s.flow.palette]) s.flow.palette = 'cool';
  if (!MODES[s.mode]) s.mode = 'areas';
  if (!TOP_METRICS.includes(s.top.metric)) s.top.metric = 'total';
  if (!PALETTES[s.top.palette]) s.top.palette = 'ylorrd';
  if (!['total', 'fare', 'tip', 'miles', 'minutes'].includes(s.rank.metric)) s.rank.metric = 'total';
  if (!PALETTES[s.rank.palette]) s.rank.palette = 'viridis';
  s.rank.minTrips = Math.max(1, Math.min(200, Number(s.rank.minTrips) || 10));
  s.top.n = Math.max(1, Math.min(5000, Number(s.top.n) || 25));
  s.flow.focus = null;
}
function buildControls() {
  const metricSel = $('metric');
  let group = null, og = null;
  for (const m of METRICS) {
    if (m.group !== group) { group = m.group; og = document.createElement('optgroup'); og.label = group; metricSel.appendChild(og); }
    const o = document.createElement('option'); o.value = m.key; o.textContent = m.label; og.appendChild(o);
  }
  let tg = null, tog = null;
  for (const key of TOP_METRICS) {
    const m = METRIC[key];
    if (m.group !== tg) { tg = m.group; tog = document.createElement('optgroup'); tog.label = tg; $('topMetric').appendChild(tog); }
    const o = document.createElement('option'); o.value = key; o.textContent = TOP_LABELS[key]; tog.appendChild(o);
  }
  for (const sel of document.querySelectorAll('.palette-select')) {
    for (const [k, p] of Object.entries(PALETTES)) {
      const o = document.createElement('option'); o.value = k; o.textContent = p.label; sel.appendChild(o);
    }
  }
}
const radio = (name, value) => { const r = document.querySelector(`input[name=${name}][value="${value}"]`); if (r) r.checked = true; };
function syncControls() {
  const s = S(), f = F(), t = T();
  $('mode').value = s.mode;
  $('modeHint').textContent = MODES[s.mode];
  $('basemap').checked = s.basemap;
  $('highlight').checked = s.highlight;
  // Top / bottom trips
  $('topMetric').value = t.metric;
  radio('topOrder', t.order); radio('topLevel', t.level); radio('topPoint', t.point); radio('topEncode', t.encode);
  $('topCount').value = t.n; $('topCountRange').value = Math.min(t.n, 500);
  $('dotColor').value = t.color; $('topPalette').value = t.palette; $('topReverse').checked = t.reverse;
  $('dotSize').value = t.maxSize; $('dotSizeOut').textContent = t.maxSize;
  $('dotOpacity').value = t.opacity; $('topOutlines').checked = t.outlines;
  $('dotColorWrap').hidden = t.encode !== 'size';
  $('topPaletteWrap').hidden = t.encode === 'size';
  $('topReverseWrap').hidden = t.encode === 'size';
  $('dotSizeLabel').textContent = t.encode === 'color' ? 'Dot size' : 'Largest dot';
  $('topListToggle').setAttribute('aria-expanded', String(t.listOpen));
  $('topSummary').hidden = !t.listOpen;
  // Zone percentiles
  const r = R();
  $('rankMetric').value = r.metric;
  radio('rankWithin', r.within); radio('rankPoint', r.point); radio('rankColor', r.color);
  $('rankMin').value = r.minTrips; $('rankMinOut').textContent = r.minTrips;
  $('rankPalette').value = r.palette; $('rankReverse').checked = r.reverse; $('rankOpacity').value = r.opacity;
  // Area stats
  $('metric').value = s.metric;
  radio('level', s.level); radio('point', s.point);
  $('minTrips').value = s.minTrips; $('minTripsOut').textContent = s.minTrips;
  $('palette').value = s.palette; $('scale').value = s.scale;
  $('clip').checked = s.clip; $('clip').disabled = s.scale === 'quantile';
  $('reverse').checked = s.reverse; $('opacity').value = s.opacity; $('ewr').checked = s.ewrInScale;
  // Flows
  radio('flowLevel', f.level); radio('flowDir', f.dir); radio('encode', f.encode); radio('focusDir', f.focusDir);
  $('topN').value = f.topN; $('topNOut').textContent = f.topN;
  $('flowMin').value = f.minTrips; $('flowMinOut').textContent = f.minTrips;
  $('loops').checked = f.loops; $('arrows').checked = f.arrows; $('outlines').checked = f.outlines;
  $('arrows').disabled = f.dir === 'both';
  $('lineColor').value = f.color; $('flowPalette').value = f.palette; $('flowScale').value = f.scale;
  $('maxWidth').value = f.maxWidth; $('maxWidthOut').textContent = f.maxWidth;
  $('flowOpacity').value = f.opacity;
  $('lineColorWrap').hidden = f.encode !== 'width';
  $('flowPaletteWrap').hidden = f.encode === 'width';
  $('flowReverseWrap').hidden = f.encode === 'width';
  $('flowReverse').checked = f.reverse;
  $('widthLabel').textContent = f.encode === 'color' ? 'Line width' : 'Thickest line';
  $('bundle').checked = f.bundle;
  $('bundleStrength').value = f.bundleStrength; $('bundleOut').textContent = f.bundleStrength;
  $('bundleWrap').hidden = !f.bundle;
  // Flow animation
  const a = A();
  $('animDuration').value = a.duration; $('animDurationOut').textContent = a.duration;
  $('animTravel').value = a.travel; $('animTravelOut').textContent = a.travel;
  $('animTravelLabel').textContent = a.realTimes ? 'Longest average trip takes' : 'Each trip takes';
  $('animReal').checked = a.realTimes; $('animLoop').checked = a.loop;
  $('animPerDot').value = String(a.perDot);
  $('animDotSize').value = a.dotSize; $('animDotSizeOut').textContent = a.dotSize;
  $('animTrails').checked = a.trails; $('animFade').checked = a.fadeLines;
  // The shared trip filters are Dash components (see app.py): Dash keeps them in step.
}
function wireControls() {
  const s = S(), f = F(), t = T();
  const local = fn => () => { fn(); syncControls(); render(); };
  const remote = fn => () => { fn(); syncControls(); loadData(); };
  const onRadio = (name, fn) => { for (const r of document.querySelectorAll(`input[name=${name}]`)) r.onchange = () => fn(r.value); };
  $('exportPng').onclick = exportPng;

  $('mode').onchange = () => {
    s.mode = $('mode').value; syncControls();
    setModeClass();
    setTimeout(() => map.invalidateSize(), 0);
    loadData();
  };

  // Top / bottom trips: ranking settings run a new query, dot styling doesn't.
  $('topMetric').onchange = remote(() => { t.metric = $('topMetric').value; });
  onRadio('topOrder', v => remote(() => { t.order = v; })());
  let countTimer = null;
  const setCount = (value, delay) => {
    t.n = Math.max(1, Math.min(5000, Math.round(Number(value)) || 1));
    $('topCount').value = t.n; $('topCountRange').value = Math.min(t.n, 500);
    clearTimeout(countTimer);
    countTimer = setTimeout(() => loadData(), delay);  // wait for the slider to settle
  };
  $('topCountRange').oninput = () => setCount($('topCountRange').value, 350);
  $('topCount').onchange = () => setCount($('topCount').value, 0);
  onRadio('topLevel', v => local(() => { t.level = v; })());
  onRadio('topPoint', v => local(() => { t.point = v; })());
  onRadio('topEncode', v => local(() => { t.encode = v; })());
  $('dotColor').oninput = local(() => { t.color = $('dotColor').value; });
  $('topPalette').onchange = local(() => { t.palette = $('topPalette').value; });
  $('topReverse').onchange = local(() => { t.reverse = $('topReverse').checked; });
  $('dotSize').oninput = local(() => { t.maxSize = Number($('dotSize').value); });
  $('dotOpacity').oninput = local(() => { t.opacity = Number($('dotOpacity').value); });
  $('topOutlines').onchange = local(() => { t.outlines = $('topOutlines').checked; });
  $('topListToggle').onclick = () => { t.listOpen = !t.listOpen; syncControls(); saveSettings(); };
  $('basemap').onchange = () => { s.basemap = $('basemap').checked; setTiles(); render(); };
  $('highlight').onchange = () => { s.highlight = $('highlight').checked; render(); };

  // Zone percentiles: ranking settings run a new query (the ranks come from SQL), colours don't.
  const r = R();
  $('rankMetric').onchange = remote(() => { r.metric = $('rankMetric').value; });
  onRadio('rankWithin', v => remote(() => { r.within = v; })());
  onRadio('rankPoint', v => remote(() => { r.point = v; })());
  let rankTimer = null;
  $('rankMin').oninput = () => {
    r.minTrips = Number($('rankMin').value); $('rankMinOut').textContent = r.minTrips;
    clearTimeout(rankTimer);
    rankTimer = setTimeout(() => loadData(), 350);  // wait for the slider to settle
  };
  onRadio('rankColor', v => local(() => { r.color = v; })());
  $('rankPalette').onchange = local(() => { r.palette = $('rankPalette').value; });
  $('rankReverse').onchange = local(() => { r.reverse = $('rankReverse').checked; });
  $('rankOpacity').oninput = local(() => { r.opacity = Number($('rankOpacity').value); });

  // Area stats
  $('metric').onchange = local(() => { s.metric = $('metric').value; });
  onRadio('level', v => local(() => { s.level = v; state.selected = null; })());
  onRadio('point', v => remote(() => { s.point = v; })());
  $('minTrips').oninput = local(() => { s.minTrips = Number($('minTrips').value); });
  $('palette').onchange = local(() => { s.palette = $('palette').value; });
  $('scale').onchange = local(() => { s.scale = $('scale').value; });
  $('clip').onchange = local(() => { s.clip = $('clip').checked; });
  $('reverse').onchange = local(() => { s.reverse = $('reverse').checked; });
  $('ewr').onchange = local(() => { s.ewrInScale = $('ewr').checked; });
  $('opacity').oninput = local(() => { s.opacity = Number($('opacity').value); });

  // Flows
  onRadio('flowLevel', v => local(() => { f.level = v; f.focus = null; })());
  onRadio('flowDir', v => local(() => { f.dir = v; })());
  onRadio('encode', v => local(() => { f.encode = v; })());
  onRadio('focusDir', v => local(() => { f.focusDir = v; })());
  $('topN').oninput = local(() => { f.topN = Number($('topN').value); });
  $('flowMin').oninput = local(() => { f.minTrips = Number($('flowMin').value); });
  $('loops').onchange = local(() => { f.loops = $('loops').checked; });
  $('arrows').onchange = local(() => { f.arrows = $('arrows').checked; });
  $('outlines').onchange = local(() => { f.outlines = $('outlines').checked; });
  $('lineColor').oninput = local(() => { f.color = $('lineColor').value; });
  $('flowPalette').onchange = local(() => { f.palette = $('flowPalette').value; });
  $('flowScale').onchange = local(() => { f.scale = $('flowScale').value; });
  $('flowReverse').onchange = local(() => { f.reverse = $('flowReverse').checked; });
  $('maxWidth').oninput = local(() => { f.maxWidth = Number($('maxWidth').value); });
  $('flowOpacity').oninput = local(() => { f.opacity = Number($('flowOpacity').value); });
  $('focusClear').onclick = () => setFocus(null);
  $('bundle').onchange = local(() => { f.bundle = $('bundle').checked; });
  $('bundleStrength').oninput = local(() => { f.bundleStrength = Number($('bundleStrength').value); });

  // Flow animation: timing / dot-count changes rebuild the dots, looks just redraw.
  const an = A();
  const animSet = (fn, rebuild) => () => { fn(); syncControls(); saveSettings(); animRefresh(rebuild); };
  $('animPlay').onclick = () => (anim.playing ? animPause() : animPlay());
  $('animRestart').onclick = animRestart;
  $('animScrub').oninput = () => animSeek(Number($('animScrub').value) / 1000 * an.duration);
  $('animDuration').oninput = animSet(() => { an.duration = Number($('animDuration').value); }, true);
  $('animTravel').oninput = animSet(() => { an.travel = Number($('animTravel').value); }, true);
  $('animReal').onchange = animSet(() => { an.realTimes = $('animReal').checked; }, true);
  $('animLoop').onchange = animSet(() => { an.loop = $('animLoop').checked; }, false);
  $('animPerDot').onchange = animSet(() => { const v = $('animPerDot').value; an.perDot = v === 'auto' ? 'auto' : Number(v); }, true);
  $('animDotSize').oninput = animSet(() => { an.dotSize = Number($('animDotSize').value); }, false);
  $('animTrails').onchange = animSet(() => { an.trails = $('animTrails').checked; }, false);
  $('animFade').onchange = animSet(() => { an.fadeLines = $('animFade').checked; }, false);
}

/* ---------- trip filters (from Dash) ---------- */
// The Services and Filter trips controls are Dash components (filter_panel() in
// app.py). A Dash callback calls this with their values whenever one changes,
// and once when the page loads. A service change only needs a new query in
// top-trips mode; loadData() works that out from the filter key.
let filtersArrived = false, appReady = false;
window.tripMapFilters = filters => {
  Object.assign(S(), filters);
  filtersArrived = true;
  if (appReady) { saveSettings(); loadData(); }
};

async function main() {
  loadSettings();
  buildControls();
  setModeClass();
  setBusy(true);
  try {
    const [meta, geo] = await Promise.all([
      fetch('/api/meta').then(r => (r.ok ? r.json() : r.json().then(b => Promise.reject(new Error(b.error))))),
      fetch('/api/zones.geojson').then(r => r.json()),
    ]);
    state.meta = meta;
    state.zoneInfo = Object.fromEntries(meta.zones.map(z => [z.id, z]));
    const badge = $('sourceBadge');
    badge.textContent = meta.source === 'test' ? 'Test data' : 'Live DB';
    badge.title = meta.label;
    badge.classList.toggle('live', meta.source !== 'test');
    const s = S();
    if (!meta.boroughs.includes(s.pickupBorough)) s.pickupBorough = 'All';
    if (!meta.boroughs.includes(s.dropoffBorough)) s.dropoffBorough = 'All';
    if (!s.start || s.start < meta.date_min || s.start > meta.date_max) s.start = meta.date_min;
    if (!s.end || s.end > meta.date_max || s.end < meta.date_min) s.end = meta.date_max;
    initMap(geo);
  } catch (err) {
    $('error').textContent = 'Startup failed: ' + err.message;
    $('error').hidden = false;
    return;
  } finally {
    setBusy(false);
  }
  syncControls();
  wireControls();
  appReady = true;
  if (filtersArrived) await loadData();  // otherwise the first Dash callback loads it
}
main();
