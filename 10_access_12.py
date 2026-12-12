"""Straight-line access to key services per neighbourhood / zone (District 12).

Method: project local coordinates to metres (equirectangular), buffer each facility
point, intersect the buffer with the area polygon, and report the share of the area
that is within 400 m (about 5 minutes on foot) and 800 m (about 10 minutes).

Adapted from kimikianfar9999/map_data 10_access_17.py for District 12.
Areas come from data/d12/neighborhoods.json (OSM, level 11) and data/d12/zones.json (level 10).
"""
import csv
import json
import math

from shapely import union_all, wkt
from shapely.geometry import Point, shape
from shapely.ops import transform

SRC = "data/d12"
OUT = "out"

poly = wkt.loads(open(f"{SRC}/boundary.wkt").read())
LAT0 = poly.centroid.y
LON0 = poly.centroid.x
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574


def to_m(x, y, z=None):
    return ((x - LON0) * MX, (y - LAT0) * MY)


def from_m(x, y, z=None):
    return (x / MX + LON0, y / MY + LAT0)


# build area list from neighborhoods.json + zones.json
areas = []
for n in json.load(open(f"{SRC}/neighborhoods.json", encoding="utf-8")):
    g = wkt.loads(n["wkt"])
    if not g.is_valid:
        g = g.buffer(0)
    areas.append({"name": n["name"], "level": "11", "osm_id": n["osm_id"],
                  "area_km2": n.get("area_km2"), "geom": g})
for z in json.load(open(f"{SRC}/zones.json", encoding="utf-8")):
    g = wkt.loads(z["wkt"])
    if not g.is_valid:
        g = g.buffer(0)
    areas.append({"name": z["name"], "level": "10", "osm_id": z["osm_id"],
                  "area_km2": z.get("area_km2"), "geom": g})

rows = list(csv.DictReader(open(f"{OUT}/region12_pois.csv", encoding="utf-8-sig")))

FACILITIES = [
    ("school", "مدرسه", "school"),
    ("pharmacy", "داروخانه", "pharmacy"),
    ("park", "پارک", "park"),
    ("bakery", "نانوایی", "bakery"),
]
RADII = [400, 800]

out = []
for a in areas:
    g = a["geom"]
    if not g.is_valid:
        g = g.buffer(0)
    gm = transform(to_m, g)
    name = a["name"]
    level = a["level"]
    row = {"area": name, "level": level, "osm_id": a["osm_id"]}
    for key, label, raw in FACILITIES:
        pts = [Point(float(r["lon"]), float(r["lat"])) for r in rows
               if r.get("category_raw") == raw]
        row[f"{key}_count"] = sum(1 for pt in pts if g.contains(pt))
        pms = [transform(to_m, pt) for pt in pts]
        for rad in RADII:
            if pms:
                covered = gm.intersection(union_all([pt.buffer(rad) for pt in pms]))
                share = covered.area / gm.area * 100 if gm.area else 0
            else:
                share = 0
            row[f"{key}_pct_{rad}"] = round(share, 1)
    # all four services together
    allpts = []
    for key, label, raw in FACILITIES:
        allpts += [transform(to_m, Point(float(r["lon"]), float(r["lat"])))
                   for r in rows if r.get("category_raw") == raw]
    for rad in RADII:
        if allpts:
            covered = gm.intersection(union_all([pt.buffer(rad) for pt in allpts]))
            row[f"any_pct_{rad}"] = round(covered.area / gm.area * 100, 1)
        else:
            row[f"any_pct_{rad}"] = 0
    out.append(row)

cols = ["area", "level", "osm_id"] + [c for c in out[0].keys() if c not in ("area", "level", "osm_id")]
with open(f"{OUT}/region12_access.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in out:
        w.writerow(r)

json.dump({"radius_m": RADII, "rows": out,
           "method": "فاصله خط مستقیم؛ ۴۰۰ متر حدود ۵ دقیقه و ۸۰۰ متر حدود ۱۰ دقیقه پیاده"},
          open(f"{OUT}/access.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

for r in out:
    print(f"{r['area']} ({r['level']}) | school {r['school_count']} 400m={r['school_pct_400']}% "
          f"| pharmacy {r['pharmacy_count']} 400m={r['pharmacy_pct_400']}% "
          f"| park {r['park_count']} 400m={r['park_pct_400']}% "
          f"| bakery {r['bakery_count']} 400m={r['bakery_pct_400']}% "
          f"| any400 {r['any_pct_400']}% any800 {r['any_pct_800']}%")
