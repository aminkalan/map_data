"""Extract the Tehran GIS repository layers (github.com/aminkalan/GIS) per mahalle.

Every shapefile in the source repository is read, cropped to District 12 and
assigned to the 20 official mahalles of the District 12 dataset (13 OSM
polygons plus 7 anchor circles).  The script writes:

  out/region12_gis_repo_inventory.csv   one row per source layer
  out/region12_gis_repo_mahalle.csv     one row per mahalle, wide metrics
  out/region12_population_mahalle.csv   census-zone population per mahalle
  out/region12_landuse_mahalle.csv      land-use area by code per mahalle

Coordinates: source layers are UTM zone 39N (EPSG:32639), except the layers
stored as lon/lat; both are handled.  Nothing comes from Google Maps.

Run:  python3 19_gis_repo_12.py [--gis /path/to/GIS]
"""
import argparse
import csv
import json
import math
import os
import sys
import collections
import unicodedata

import shapefile
from shapely.geometry import Polygon, MultiPolygon, Point, LineString, MultiLineString, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from pyproj import Transformer

OUT = "out"
TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32639", always_xy=True)

ap = argparse.ArgumentParser()
ap.add_argument("--gis", default=os.environ.get("GIS_REPO", "/tmp/GIS"))
ARGS = ap.parse_args()
GIS = ARGS.gis

# ---------------------------------------------------------------- source layers
# slug, path under the repository, geometry kind, optional attribute sums
LAYERS = [
    # district 12 package
    ("farsude", "منطقه 12/Farsude.shp", "poly", None),
    ("green", "منطقه 12/Green.shp", "poly", None),
    ("land_use", "منطقه 12/Land_use.shp", "poly", None),
    ("metro_station", "منطقه 12/Metro_Station.shp", "point", None),
    ("metro_line", "منطقه 12/Metro_line.shp", "line", None),
    ("tarikhi", "منطقه 12/Tarikhi.shp", "line", None),
    ("road", "منطقه 12/Road.shp", "line", None),
    # city-wide
    ("population", "Population/population.shp", "poly",
     ["POPULATION", "NO_FAMILY", "POP_MEN", "POP_WOMEN", "POP_LITRAC",
      "POP_WORKER", "POP_NOWORK", "SUM_VAHED", "POP_OVER6", "POP_OVER10",
      "POP_UNDER5"]),
    ("tehran_park", "Tehran_park/Tehran_park.shp", "poly", None),
    ("zoning", "Zoning/teh_zonning.shp", "poly", None),
    ("park_museum", "hotel camp muzeh/park-shape.shp", "poly", None),
    ("parking", "hotel camp muzeh/parking-shape.shp", "poly", None),
    ("hotel", "hotel camp muzeh/hotel-shape.shp", "poly", None),
    ("museum", "hotel camp muzeh/museum-shape.shp", "poly", None),
    ("camping", "hotel camp muzeh/camping-shape.shp", "poly", None),
    ("pool", "hotel camp muzeh/pool-shape.shp", "poly", None),
    ("service_area", "hotel camp muzeh/service-area-shape.shp", "poly", None),
    ("tribe_camp", "hotel camp muzeh/tribe-camp-shape.shp", "poly", None),
    ("sport_area", "sport/sport-area-shape.shp", "poly", None),
    ("stadium", "sport/stadium-shape.shp", "poly", None),
    ("education_center", "elmi/education-center-shape.shp", "poly", None),
    ("education_area", "elmi/education-area-shape.shp", "poly", None),
    ("library", "elmi/library-shape.shp", "poly", None),
    ("administrative_area", "elmi/administrativ-area-shape.shp", "poly", None),
    ("medical_center", "medical/medical-center-shape.shp", "poly", None),
    ("medical_area", "medical/medical-area-shape.shp", "poly", None),
    ("cemetery", "history shrin/cemetery-shape.shp", "poly", None),
    ("historical_site", "history shrin/historical-site-shape.shp", "poly", None),
    ("monument", "history shrin/monum-histor-shape.shp", "poly", None),
    ("worship_area", "history shrin/place-of-worship-shape.shp", "poly", None),
    ("ruins", "history shrin/ruins-shape.shp", "poly", None),
    ("shrine", "history shrin/shrine-shape.shp", "poly", None),
    ("tomb", "history shrin/tomb-shape.shp", "poly", None),
    ("commercial_area", "economic/commercial-area-shape.shp", "poly", None),
    ("factory", "economic/factory-shape.shp", "poly", None),
    ("industrial_complex", "economic/indust-complex-shape.shp", "poly", None),
    ("customs", "economic/customs-shape.shp", "poly", None),
    ("exhibition", "economic/exhibition-grounds-shape.shp", "poly", None),
    ("police_station", "police militari/police-station-shape.shp", "poly", None),
    ("military_area", "police militari/military-area-shape.shp", "poly", None),
    ("bus_terminal", "air-metro/bus-terminal-shape.shp", "poly", None),
    ("metro_station_city", "air-metro/rail-metro-station-shape.shp", "poly", None),
    ("forest", "vegetation/forest-shape.shp", "poly", None),
    ("grass", "vegetation/grass-shape.shp", "poly", None),
    ("orchard", "vegetation/orchard-shape.shp", "poly", None),
    ("woods", "vegetation/woods-shape.shp", "poly", None),
    ("bush", "vegetation/bush-shape.shp", "poly", None),
    ("cultivation", "vegetation/cultivation-shape.shp", "poly", None),
    ("vineyard", "vegetation/vine-yard-shape.shp", "poly", None),
    ("river_area", "water/river-shape.shp", "poly", None),
    ("pond", "water/pond-shape.shp", "poly", None),
    ("lake", "water/lake-shape.shp", "poly", None),
    ("flood_way", "water/flood-way-shape.shp", "poly", None),
    ("water_reservoir", "water/water-reservoir-shape.shp", "poly", None),
    ("canal", "canal/canal-line.shp", "line", None),
    ("drainage", "canal/drainage-line.shp", "line", None),
    ("embankment", "canal/embankment-line.shp", "line", None),
    ("qanat", "river gant/qanat-line.shp", "line", None),
    ("river_line", "river gant/river-line.shp", "line", None),
    ("stream_ditch", "river gant/stream-and-ditch-line.shp", "line", None),
    ("dam", "river gant/dam-line.shp", "line", None),
    ("freeway", "road 1/freeway-line.shp", "line", None),
    ("highway", "road 1/highway-line.shp", "line", None),
    ("asphalt_road", "road 1/asphalt-road1-line.shp", "line", None),
    ("path", "road 1/path-line.shp", "line", None),
    ("railway", "road 1/single-railway-line.shp", "line", None),
    ("all_roads", "road/roads-line.shp", "line", None),
    ("major_roads", "GIS - معابر تهران/major_roads.shp", "line",
     ["LENGTH"]),
    ("street", "squar stree brigh/street-line.shp", "line", None),
    ("bridge", "squar stree brigh/bridge-line-line.shp", "line", None),
    ("power_line", "hesar/power-line-line.shp", "line", None),
    ("fence", "hesar/fence-line.shp", "line", None),
    ("mine", "oil snad rec/mine-shape.shp", "poly", None),
    ("rock", "oil snad rec/rock-shape.shp", "poly", None),
    ("sand_shur", "oil snad rec/sand-shur-shape.shp", "poly", None),
]

# old district package DBFs use the Windows Arabic code page
CP1256_LAYERS = {"farsude", "green", "land_use", "metro_station", "metro_line",
                 "tarikhi", "road"}


def read_csv(name):
    with open(os.path.join(OUT, name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fnum(v):
    try:
        return float(str(v).replace("٫", ".").replace("%", "").strip())
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- mahalle areas
mapping = {r["محله رسمی"]: r for r in read_csv("region12_neighborhood_mapping.csv")}
gj = json.load(open(os.path.join(OUT, "region12_neighborhoods.geojson"), encoding="utf-8"))
polys = {}
for f in gj["features"]:
    coords = f["geometry"]["coordinates"]
    ring = coords[0] if f["geometry"]["type"] == "Polygon" else coords[0][0]
    polys[f["properties"]["name"]] = Polygon([TO_UTM.transform(x, y) for x, y in ring]).buffer(0)

anchors = {}
for name, r in mapping.items():
    lat, lon = fnum(r["عرض نقطه شاخص"]), fnum(r["طول نقطه شاخص"])
    rad = fnum(r["شعاع (متر)"])
    if lat and lon and rad:
        x, y = TO_UTM.transform(lon, lat)
        anchors[name] = (Point(x, y), rad)

def canon(s):
    """Fold ZWNJ, spacing and Arabic letter variants so names always match."""
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace("\u200c", "").replace("\u200f", "").replace(" ", "")
    return s.replace("ي", "ی").replace("ك", "ک").strip()


raw = dict(polys)
for name, (pt, rad) in anchors.items():
    raw[name] = pt.buffer(rad)
geom = {canon(n): g for n, g in raw.items()}
order = [r["name"] for r in read_csv("region12_official_neighborhoods.csv")]
names = [n for n in order if canon(n) in geom]
missing = [n for n in order if canon(n) not in geom]
if missing:
    print("WARNING - no geometry for:", missing)
geom = {n: geom[canon(n)] for n in names}
area_m2 = {n: geom[n].area for n in names}
tree = STRtree([geom[n] for n in names])


def assign(g):
    """Return the mahalle name for a geometry (polygon/line/point)."""
    if g.is_empty:
        return None
    if g.geom_type == "Polygon":
        rep = g.representative_point()
    elif g.geom_type == "LineString":
        rep = g.interpolate(0.5, normalized=True)
    else:
        rep = g
    hits = tree.query(rep)
    for i in hits:
        if geom[names[i]].contains(rep):
            return names[i]
    # from here: geometry straddles mahalle edges or sits in a gap
    if g.geom_type in ("Polygon", "LineString"):
        hits = tree.query(g)
        best, best_share = None, 0.0
        for i in hits:
            inter = geom[names[i]].intersection(g)
            share = inter.area if g.geom_type == "Polygon" else inter.length
            if share > best_share:
                best, best_share = names[i], share
        if best:
            return best
    # anchors: nearest anchor centre inside its radius
    for name, (pt, rad) in anchors.items():
        if rep.distance(pt) <= rad:
            return name
    return None


def shape_geom(shp):
    pts = shp.points
    if shp.shapeType in (1, 11, 21):  # point, pointZ, pointM
        return Point(pts[0])
    parts = list(shp.parts) + [len(pts)]
    rings = [pts[parts[i]:parts[i + 1]] for i in range(len(parts) - 1)]
    if shp.shapeType in (3, 13, 23):  # polyline, polylineZ, polylineM
        lines = [LineString(r) for r in rings if len(r) >= 2]
        return lines[0] if len(lines) == 1 else MultiLineString(lines)
    try:
        if len(rings) == 1:
            return Polygon(rings[0]).buffer(0)
        poly = Polygon(rings[0], rings[1:])
        if poly.is_valid:
            return poly
    except Exception:
        pass
    return unary_union([Polygon(r).buffer(0) for r in rings if len(r) >= 4])


def shapely_transform(g):
    from shapely.ops import transform as shp_transform
    return shp_transform(lambda x, y: TO_UTM.transform(x, y), g)


# ---------------------------------------------------------------- aggregation
metrics = {n: collections.defaultdict(float) for n in names}
inventory = []


for slug, rel, kind, attrs in LAYERS:
    path = os.path.join(GIS, rel)
    if not os.path.exists(path):
        inventory.append({"لایه": slug, "فایل": rel, "رکورد": 0, "در منطقه ۱۲": 0,
                          "نوع": kind, "وضعیت": "فایل پیدا نشد"})
        continue
    enc = "cp1256" if slug in CP1256_LAYERS else "utf-8"
    try:
        rd = shapefile.Reader(path, encoding=enc, encodingErrors="replace")
    except Exception:
        rd = shapefile.Reader(path, encoding="utf-8", encodingErrors="replace")
    n_total = n_hit = skipped = 0
    # layers without a .prj are detected by their extent: degrees or UTM metres
    degrees = max(abs(v) for v in rd.bbox) < 360
    try:
        for sr in rd.iterShapeRecords():
            n_total += 1
            try:
                g = shape_geom(sr.shape)
                if g is None or g.is_empty:
                    skipped += 1
                    continue
                if degrees:
                    g = shapely_transform(g)
                if g.is_empty or not g.is_valid:
                    g = g.buffer(0)
                if g.is_empty:
                    skipped += 1
                    continue
                nm = assign(g)
                if nm is None:
                    continue
                # the census zones are counted only for polygon mahalles; the
                # anchor circles overlap them and would count people twice
                if slug == "population" and nm not in polys:
                    continue
                n_hit += 1
                clip = geom[nm].intersection(g)
                if kind == "poly":
                    metrics[nm][slug + "__count"] += 1
                    if slug == "land_use":
                        try:
                            code = int(float(sr.record["NEW_LU"]))
                        except Exception:
                            code = 0
                        metrics[nm][f"land_use__code{code}__area_m2"] += clip.area
                    else:
                        metrics[nm][slug + "__area_m2"] += clip.area
                elif kind == "line":
                    metrics[nm][slug + "__count"] += 1
                    metrics[nm][slug + "__length_m"] += clip.length
                else:
                    metrics[nm][slug + "__count"] += 1
                if attrs:
                    for a in attrs:
                        try:
                            metrics[nm][slug + "__" + a] += float(sr.record[a] or 0)
                        except Exception:
                            pass
            except Exception:
                skipped += 1
    finally:
        rd.close()
    inventory.append({"لایه": slug, "فایل": rel, "رکورد": n_total,
                      "در منطقه ۱۲": n_hit, "نوع": kind,
                      "وضعیت": "خوانده شد" + (f" ({skipped} رد شد)" if skipped else "")})
    print(f"{slug:22s} {n_total:7d} total {n_hit:5d} in district")

# ---------------------------------------------------------------- outputs
inv_cols = ["لایه", "فایل", "رکورد", "در منطقه ۱۲", "نوع", "وضعیت"]
with open(os.path.join(OUT, "region12_gis_repo_inventory.csv"), "w",
          encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=inv_cols)
    w.writeheader()
    w.writerows(inventory)

# population layer: keep census-zone fields of the population layer only
pop_keys = [k for n in names for k in metrics[n] if k.startswith("population__")]
metric_keys = sorted({k for n in names for k in metrics[n]})
core_keys = [k for k in metric_keys if not k.startswith("population__")]
pop_cols = [f"population__{a}" for a in LAYERS[7][3]]

with open(os.path.join(OUT, "region12_gis_repo_mahalle.csv"), "w",
          encoding="utf-8-sig", newline="") as f:
    cols = ["mahalle", "area_km2"] + core_keys
    w = csv.writer(f)
    w.writerow(cols)
    for n in names:
        row = [n, round(area_m2[n] / 1e6, 4)]
        row += [round(metrics[n].get(k, 0.0), 3) for k in core_keys]
        w.writerow(row)

# official mahalle population table from the repository (data.tehran.ir)
MAH_MAP = {
    "دروازه شميران": "دروازه شمیران", "کوثر": "کوثر", "سنگلج": "سنگلج",
    "مختاري-تختي": "تختی", "هرندي": "هرندی", "آبشار-دردار": "آبشار",
    "ايران": "ایران", "قيام": "قیام", "بهارستان": "بهارستان",
    "امامزاده يحيي": "امامزاده یحیی", "فردوسي": "فردوسی", "بازار": "بازار",
    "ارگ-پامنار": "ارگ و پامنار (یکجا)",
}
api_pop = {}
xlsx = os.path.join(GIS, "static", "tehran-mahalat-population (5).xlsx")
if os.path.exists(xlsx):
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    for r in wb.active.iter_rows(min_row=2, values_only=True):
        if r and r[2] == 12 and r[1]:
            nm = canon(str(r[1]))
            key = next((v for k, v in MAH_MAP.items() if canon(k) == nm), None)
            if key:
                api_pop[key] = r[3]

with open(os.path.join(OUT, "region12_population_mahalle.csv"), "w",
          encoding="utf-8-sig", newline="") as f:
    cols = ["mahalle", "area_km2", "census_zones"] + [
        c.replace("population__", "") for c in pop_cols] + [
        "population_api_data_tehran_ir", "source_note"]
    w = csv.writer(f)
    w.writerow(cols)
    for n in names:
        pop = round(metrics[n].get("population__POPULATION", 0.0))
        api = api_pop.get(n, "")
        note = ("census zones of the GIS repository" if n in polys
                else "no polygon, so no census zone falls inside the circle")
        w.writerow([n, round(area_m2[n] / 1e6, 4),
                    round(metrics[n].get("population__count", 0.0))] +
                   [round(metrics[n].get(col, 0.0)) for col in pop_cols] +
                   [api, note])

# land use shares by code (code 2 is the green space class: it matches Green.shp)
codes = sorted({int(k.split("__")[1][4:]) for n in names for k in metrics[n]
                if k.startswith("land_use__code")})
with open(os.path.join(OUT, "region12_landuse_mahalle.csv"), "w",
          encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["mahalle", "area_km2", "land_use_total_m2"] +
               [f"code{c}_area_m2" for c in codes] +
               [f"code{c}_pct" for c in codes])
    for n in names:
        lu = {c: metrics[n].get(f"land_use__code{c}__area_m2", 0.0) for c in codes}
        tot = sum(lu.values())
        w.writerow([n, round(area_m2[n] / 1e6, 4), round(tot, 1)] +
                   [round(lu[c], 1) for c in codes] +
                   [round(100.0 * lu[c] / tot, 2) if tot else "" for c in codes])

print("done:", len(names), "mahalles,", len(metric_keys), "metric columns")
print("check population:", {n: round(metrics[n].get("population__POPULATION", 0))
                            for n in names})
print("check green m2:", {n: round(metrics[n].get("green__area_m2", 0))
                          for n in names})
print("check farsude m2:", {n: round(metrics[n].get("farsude__area_m2", 0))
                            for n in names})
print("check metro stations:", sum(metrics[n].get("metro_station__count", 0)
                                    for n in names))
