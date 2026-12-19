"""Read the TLC taxi zone shapefile and convert it to GeoJSON.

The shapefile in data/taxi_data/source/taxi_zones is projected in NY State Plane
(Long Island, US survey feet). Web maps need longitude/latitude, so this
module reads the .shp/.dbf files directly and converts every point with the
inverse Lambert Conformal Conic projection. It uses only the standard
library, so no extra packages (pyshp, pyproj, geopandas) are needed.
"""
import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent  # Artifact/ -> repo root
SHAPEFILE = REPO / 'data' / 'taxi_data' / 'source' / 'taxi_zones' / 'taxi_zones.shp'
CACHE = ROOT / 'cache' / 'taxi_zones.geojson'

# --- NAD83 / New York Long Island (ftUS), values from taxi_zones.prj -------
_A = 6378137.0                     # GRS80 semi-major axis (m)
_F = 1 / 298.257222101             # GRS80 flattening
_E = math.sqrt(2 * _F - _F * _F)   # eccentricity
_FT = 0.304800609601219            # US survey foot in metres
_FALSE_EASTING = 984250.0 * _FT
_FALSE_NORTHING = 0.0
_LON0 = math.radians(-74.0)
_LAT0 = math.radians(40.1666666666667)
_LAT1 = math.radians(41.0333333333333)
_LAT2 = math.radians(40.6666666666667)


def _m(phi):
    return math.cos(phi) / math.sqrt(1 - (_E * math.sin(phi)) ** 2)


def _t(phi):
    es = _E * math.sin(phi)
    return math.tan(math.pi / 4 - phi / 2) / ((1 - es) / (1 + es)) ** (_E / 2)


_N = (math.log(_m(_LAT1)) - math.log(_m(_LAT2))) / (math.log(_t(_LAT1)) - math.log(_t(_LAT2)))
_BIG_F = _m(_LAT1) / (_N * _t(_LAT1) ** _N)
_RHO0 = _A * _BIG_F * _t(_LAT0) ** _N


def to_lonlat(x_ft, y_ft):
    """Convert State Plane feet to (longitude, latitude) in degrees."""
    x = x_ft * _FT - _FALSE_EASTING
    y = y_ft * _FT - _FALSE_NORTHING
    rho = math.copysign(math.hypot(x, _RHO0 - y), _N)
    theta = math.atan2(x, _RHO0 - y)
    t = (rho / (_A * _BIG_F)) ** (1 / _N)
    lon = theta / _N + _LON0
    phi = math.pi / 2 - 2 * math.atan(t)
    for _ in range(8):
        es = _E * math.sin(phi)
        phi = math.pi / 2 - 2 * math.atan(t * ((1 - es) / (1 + es)) ** (_E / 2))
    return math.degrees(lon), math.degrees(phi)


# --- Minimal .shp / .dbf readers -------------------------------------------
def read_dbf(path):
    """Return the attribute table of a dBase III file as a list of dicts."""
    data = Path(path).read_bytes()
    count, header_len, record_len = struct.unpack('<IHH', data[4:12])
    fields, pos = [], 32
    while data[pos] != 0x0D:
        name = data[pos:pos + 11].split(b'\x00')[0].decode('ascii')
        kind = chr(data[pos + 11])
        size = data[pos + 16]
        fields.append((name, kind, size))
        pos += 32
    rows = []
    for i in range(count):
        start = header_len + i * record_len
        record = data[start:start + record_len]
        if record[:1] == b'*':          # deleted record
            continue
        offset, row = 1, {}
        for name, kind, size in fields:
            raw = record[offset:offset + size].decode('utf-8', 'replace').strip()
            offset += size
            if kind in 'NF':
                row[name] = (float(raw) if '.' in raw else int(raw)) if raw else None
            else:
                row[name] = raw
        rows.append(row)
    return rows


def read_shp(path):
    """Yield each polygon record as a list of rings of (x, y) points."""
    data = Path(path).read_bytes()
    pos = 100
    while pos < len(data):
        _, length = struct.unpack('>II', data[pos:pos + 8])
        content = data[pos + 8:pos + 8 + length * 2]
        pos += 8 + length * 2
        shape_type = struct.unpack('<i', content[:4])[0]
        if shape_type == 0:
            yield []
            continue
        if shape_type not in (5, 15, 25):
            raise ValueError(f'Unsupported shape type {shape_type}')
        num_parts, num_points = struct.unpack('<ii', content[36:44])
        parts = list(struct.unpack(f'<{num_parts}i', content[44:44 + 4 * num_parts]))
        base = 44 + 4 * num_parts
        flat = struct.unpack(f'<{2 * num_points}d', content[base:base + 16 * num_points])
        points = list(zip(flat[0::2], flat[1::2]))
        parts.append(num_points)
        yield [points[a:b] for a, b in zip(parts[:-1], parts[1:])]


def _signed_area(ring):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1])) / 2


def _centroid(ring):
    area = _signed_area(ring)
    if area == 0:
        xs, ys = zip(*ring)
        return sum(xs) / len(xs), sum(ys) / len(ys)
    cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        cross = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    return cx / (6 * area), cy / (6 * area)


def _group_rings(rings):
    """Group shapefile rings into polygons (outer ring + holes).

    Shapefile outer rings run clockwise (negative signed area) and holes run
    counter-clockwise. GeoJSON wants outer rings counter-clockwise, so rings
    are reversed while converting.
    """
    polygons = []
    for ring in rings:
        if len(ring) < 4:
            continue
        if _signed_area(ring) <= 0 or not polygons:
            polygons.append([ring])
        else:
            polygons[-1].append(ring)
    return polygons


def zone_shapes():
    """Return [(attributes, rings_in_feet)] for every shapefile record."""
    attrs = read_dbf(SHAPEFILE.with_suffix('.dbf'))
    return list(zip(attrs, read_shp(SHAPEFILE)))


def zone_centroids():
    """Return {LocationID: (x_ft, y_ft)} using each zone's largest ring."""
    centroids = {}
    for attrs, rings in zone_shapes():
        if not rings:
            continue
        largest = max(rings, key=lambda r: abs(_signed_area(r)))
        zone = int(attrs['LocationID'])
        if zone not in centroids:
            centroids[zone] = _centroid(largest)
    return centroids


def build_geojson():
    """Convert the shapefile to a GeoJSON FeatureCollection (lon/lat)."""
    features = []
    for attrs, rings in zone_shapes():
        if not rings:
            continue
        coords = []
        for polygon in _group_rings(rings):
            coords.append([
                [[round(c, 6) for c in to_lonlat(x, y)] for x, y in reversed(ring)]
                for ring in polygon
            ])
        features.append({
            'type': 'Feature',
            'properties': {
                'zone': int(attrs['LocationID']),
                'name': attrs['zone'],
                'borough': attrs['borough'],
            },
            'geometry': {'type': 'MultiPolygon', 'coordinates': coords},
        })
    return {'type': 'FeatureCollection', 'features': features}


def geojson_bytes():
    """Return the zone GeoJSON, building and caching it on first use."""
    if CACHE.exists() and CACHE.stat().st_mtime >= SHAPEFILE.stat().st_mtime:
        return CACHE.read_bytes()
    payload = json.dumps(build_geojson(), separators=(',', ':')).encode('utf-8')
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(payload)
    return payload


if __name__ == '__main__':
    data = json.loads(geojson_bytes())
    print(f"{len(data['features'])} features written to {CACHE}")
    lon, lat = to_lonlat(*zone_centroids()[161])
    print(f'Midtown Center (161) centroid: {lat:.4f}, {lon:.4f}')
