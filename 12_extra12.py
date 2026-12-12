"""Fetch extra open sources for District 12 and measure what they add.

Sources (no Google):
  * Overture Maps divisions  -> neighbourhood / nاحیه polygons (ODbL, OSM-derived)
  * Overture Maps places     -> POIs from Meta, Foursquare, Microsoft
  * Wikidata                 -> landmarks, heritage status, Wikipedia links (CC0)

Input : data/d12/boundary.wkt, neighborhoods.json, official_neighborhoods.json,
        out/region12_pois.csv (OSM baseline)
Output: data/d12/extra/*, out/region12_extra_*.csv, out/region12_extra_stats.json
"""
import csv
import json
import os
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

import duckdb
from shapely import wkt
from shapely.geometry import Point, mapping, shape
from shapely.prepared import prep

from common12 import hav

SRC = "data/d12"
EXTRA = os.path.join(SRC, "extra")
OUT = "out"
os.makedirs(EXTRA, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

REL = "2026-11-18.0"  # Overture release, see https://stac.overturemaps.org/catalog.json
BASE = f"s3://overturemaps-us-west-2/release/{REL}"

district_wkt = open(os.path.join(SRC, "boundary.wkt")).read().strip()
district = wkt.loads(district_wkt)
dprep = prep(district)
minx, miny, maxx, maxy = district.bounds

neigh = json.load(open(os.path.join(SRC, "neighborhoods.json")))
for n in neigh:
    n["geom"] = wkt.loads(n["wkt"])
    n["prep"] = prep(n["geom"])
neigh_by_size = sorted(neigh, key=lambda n: n["area_km2"])
offmap = json.load(open(os.path.join(SRC, "official_neighborhoods.json")))
ALIAS = offmap["aliases"]
SUBS = [o for o in offmap["official"] if o.get("anchor")]
OFFICIAL = [o["name"] for o in offmap["official"]]


def norm(s):
    return (s or "").replace("\u200c", "").replace(" ", "").replace("ي", "ی").replace("ك", "ک")


OFF_BY_NORM = {norm(n): n for n in OFFICIAL}
ALIAS_NORM = {norm(k): v for k, v in ALIAS.items()}


def to_official(nm):
    nm = nm or ""
    n2 = norm(ALIAS_NORM.get(norm(nm), nm))
    return OFF_BY_NORM.get(n2, nm)


def official_label(nm, lon, lat):
    base = to_official(nm)
    best, bd = "", 1e9
    for s in SUBS:
        d = hav((lon, lat), tuple(s["anchor"]))
        if d <= s["radius_m"] and d < bd:
            best, bd = s["name"], d
    return best or base


def locate(lon, lat):
    p = Point(lon, lat)
    for n in neigh_by_size:
        if n["prep"].contains(p):
            return n["name"]
    best, dist = "", 1e9
    for n in neigh:
        d = n["geom"].distance(p)
        if d < dist:
            best, dist = n["name"], d
    return best if dist <= 0.004 else ""


con = duckdb.connect()
con.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;")
con.execute("SET geometry_always_xy=true; SET s3_region='us-west-2';")

dist_shadow = f"""WITH d AS (SELECT ST_GeomFromText('{district_wkt}') g)"""
bbox_sql = (f"bbox.xmin BETWEEN {minx - 0.02} AND {maxx + 0.02} "
            f"AND bbox.ymin BETWEEN {miny - 0.02} AND {maxy + 0.02}")

stats = {"overture_release": REL, "sources": {}}

# ------------------------------------------------------- Overture divisions
print("overture divisions ...")
div_rows = con.execute(
    f"""{dist_shadow}
    SELECT id, names.primary, names.common['en'] AS en, subtype, admin_level,
           ST_X(ST_Centroid(geometry)) AS lon, ST_Y(ST_Centroid(geometry)) AS lat,
           ST_Area(ST_Transform(geometry, 'OGC:CRS84', 'EPSG:3857')) / 1e6
             * pow(cos(radians(ST_Y(ST_Centroid(geometry)))), 2) AS km2,
           ST_Area(ST_Intersection(geometry, d.g)) / ST_Area(d.g) AS share,
           ST_AsGeoJSON(geometry) AS gj
    FROM read_parquet('{BASE}/theme=divisions/type=division_area/*.parquet'), d
    WHERE {bbox_sql} AND ST_Intersects(geometry, d.g)
    ORDER BY share DESC""").fetchall()
divs = [
    {"id": r[0], "name": r[1], "name_en": r[2], "subtype": r[3], "admin_level": r[4],
     "lon": r[5], "lat": r[6], "area_km2": round(r[7], 4), "share_in_district": round(r[8], 4),
     "official": OFF_BY_NORM.get(norm(ALIAS_NORM.get(norm(r[1]), r[1])), ""),
     "geom": shape(json.loads(r[9]))}
    for r in div_rows
]
with open(os.path.join(EXTRA, "overture_divisions.geojson"), "w") as f:
    json.dump({"type": "FeatureCollection", "features": [
        {"type": "Feature",
         "properties": {k: v for k, v in d.items() if k not in ("id", "geom")},
         "geometry": json.loads(r[9])} for d, r in zip(divs, div_rows)]}, f, ensure_ascii=False)

matched = {d["official"]: d for d in divs if d["official"]}
with open(os.path.join(OUT, "region12_extra_neighborhoods.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["official_neighborhood", "overture_name", "name_en", "subtype",
                "area_km2", "share_in_district", "status"])
    for name in OFFICIAL:
        d = matched.get(name)
        if d:
            w.writerow([name, d["name"], d["name_en"] or "", d["subtype"],
                        d["area_km2"], d["share_in_district"], "چندضلعی Overture"])
        else:
            w.writerow([name, "", "", "", "", "", "بدون چندضلعی (نقطه شاخص)"])

areas = [d["area_km2"] for d in divs if d["official"] and d["subtype"] == "neighborhood"]
stats["sources"]["overture_divisions"] = {
    "polygons_intersecting": len(divs),
    "official_matched": len(matched),
    "official_missing": [n for n in OFFICIAL if n not in matched],
    "microhood": sum(1 for d in divs if d["subtype"] == "microhood"),
    "macrohood": [d["name"] for d in divs if d["subtype"] == "macrohood"],
    "neighborhood_area_km2_sum": round(sum(areas), 3),
    "area_diff_vs_osm": {to_official(n["name"]): round(matched[to_official(n["name"])]["area_km2"] - n["area_km2"], 3)
                         for n in neigh if to_official(n["name"]) in matched},
    "iou_vs_osm": {to_official(n["name"]): round(
        n["geom"].intersection(matched[to_official(n["name"])]["geom"]).area /
        max(n["geom"].union(matched[to_official(n["name"])]["geom"]).area, 1e-12), 3)
        for n in neigh if to_official(n["name"]) in matched},
    "license": "ODbL (OSM-derived)",
}
print("  matched", len(matched), "/ 20")

# ---------------------------------------------------------- Overture places
print("overture places ...")
place_rows = con.execute(
    f"""{dist_shadow}
    SELECT id, names.primary, taxonomy.primary, confidence,
           ST_X(geometry) AS lon, ST_Y(geometry) AS lat,
           array_to_string(list_transform(sources, lambda x: coalesce(x.dataset, '')), ';') AS ds
    FROM read_parquet('{BASE}/theme=places/type=place/*.parquet'), d
    WHERE {bbox_sql} AND ST_Intersects(geometry, d.g)""").fetchall()

osm = list(csv.DictReader(open(os.path.join(OUT, "region12_pois.csv"), encoding="utf-8-sig")))
grid = defaultdict(list)
for r in osm:
    if not r["lat"]:
        continue
    grid[(int(float(r["lon"]) * 1000), int(float(r["lat"]) * 1000))].append(
        (norm(r["name"]), float(r["lon"]), float(r["lat"])))


def near_osm(name, lon, lat, radius=60):
    """'name' = same name within radius, 'near' = only a different record nearby, '' = none."""
    cx, cy = int(lon * 1000), int(lat * 1000)
    hit = ""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for n2, o_lon, o_lat in grid.get((cx + dx, cy + dy), []):
                if hav((lon, lat), (o_lon, o_lat)) <= radius:
                    if name and n2 == norm(name):
                        return "name"
                    hit = "near"
    return hit


places = []
for pid, nm, cat, conf, lon, lat, ds in place_rows:
    dup = near_osm(nm, lon, lat, 80)
    places.append({"id": pid, "name": nm or "", "category": cat or "", "confidence": conf,
                   "lon": round(lon, 7), "lat": round(lat, 7), "sources": ds,
                   "neighborhood": locate(lon, lat),
                   "official": official_label(locate(lon, lat), lon, lat),
                   "duplicate": dup})
with open(os.path.join(EXTRA, "overture_places.jsonl"), "w") as f:
    for p in places:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")

with open(os.path.join(OUT, "region12_extra_places.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["name", "category", "official_neighborhood", "lat", "lon",
                "osm_status", "confidence", "sources", "overture_id"])
    for p in sorted(places, key=lambda x: (x["official"], x["name"])):
        st = {"name": "تکراری با OSM", "near": "نزدیک رکورد OSM، نام متفاوت"}.get(
            p["duplicate"], "جدید")
        w.writerow([p["name"], p["category"].replace("_", " "), p["official"], p["lat"],
                    p["lon"], st, round(p["confidence"], 3), p["sources"], p["id"]])

new_p = [p for p in places if p["duplicate"] == ""]
stats["sources"]["overture_places"] = {
    "total": len(places),
    "new_vs_osm": len(new_p),
    "duplicate_name": sum(1 for p in places if p["duplicate"] == "name"),
    "near_other_name": sum(1 for p in places if p["duplicate"] == "near"),
    "new_top_categories": Counter(p["category"] for p in new_p).most_common(10),
    "top_categories": Counter(p["category"] for p in places).most_common(10),
    "per_official_new": Counter(p["official"] for p in new_p).most_common(),
    "dataset_mix": Counter(d for p in places for d in p["sources"].split(";") if d).most_common(),
    "license": "source-dependent (CDLA-Permissive-2.0 / Apache-2.0); Divisions ODbL",
}
print("  places", len(places), "new", len(new_p))

# --------------------------------------------------------------- Wikidata
print("wikidata ...")
QUERY = f"""SELECT ?item ?itemLabel ?coord ?typeLabel ?heritageLabel ?article ?image WHERE {{
 SERVICE wikibase:box {{
  ?item wdt:P625 ?coord .
  bd:serviceParam wikibase:cornerSouthWest "Point({minx - 0.02} {miny - 0.02})"^^geo:wktLiteral;
                  wikibase:cornerNorthEast "Point({maxx + 0.02} {maxy + 0.02})"^^geo:wktLiteral.
 }}
 OPTIONAL {{ ?item wdt:P31 ?type }}
 OPTIONAL {{ ?item wdt:P1435 ?heritage }}
 OPTIONAL {{ ?article schema:about ?item; schema:isPartOf <https://fa.wikipedia.org/>. }}
 OPTIONAL {{ ?item wdt:P18 ?image }}
 SERVICE wikibase:label {{ bd:serviceParam wikibase:language "fa,en". }}
}}"""
url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": QUERY, "format": "json"})
req = urllib.request.Request(url, headers={
    "User-Agent": "map-data-district12/1.0 (https://github.com/aminkalan/map_data)",
    "Accept": "application/sparql-results+json"})
wd = json.load(urllib.request.urlopen(req, timeout=120))["results"]["bindings"]

items = {}
for r in wd:
    qid = r["item"]["value"].rsplit("/", 1)[-1]
    if qid not in items:
        lon, lat = r["coord"]["value"].split("Point(")[-1].rstrip(")").split()
        items[qid] = {"qid": qid, "name": r.get("itemLabel", {}).get("value", qid),
                      "types": set(), "heritage": set(), "wikipedia": "", "image": "",
                      "lon": round(float(lon), 7), "lat": round(float(lat), 7)}
    it = items[qid]
    if "typeLabel" in r:
        it["types"].add(r["typeLabel"]["value"])
    if "heritageLabel" in r:
        it["heritage"].add(r["heritageLabel"]["value"])
    if "article" in r and not it["wikipedia"]:
        it["wikipedia"] = r["article"]["value"]
    if "image" in r and not it["image"]:
        it["image"] = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(
            r["image"]["value"].rsplit("/", 1)[-1])

marks = []
for it in items.values():
    if not dprep.contains(Point(it["lon"], it["lat"])):
        continue
    it["types"] = ";".join(sorted(it["types"]))
    it["heritage"] = ";".join(sorted(it["heritage"]))
    it["neighborhood"] = locate(it["lon"], it["lat"])
    it["official"] = official_label(it["neighborhood"], it["lon"], it["lat"])
    it["in_osm"] = near_osm(it["name"], it["lon"], it["lat"]) is True
    marks.append(it)
marks.sort(key=lambda x: (x["official"], x["name"]))

with open(os.path.join(EXTRA, "wikidata_landmarks.jsonl"), "w") as f:
    for m in marks:
        f.write(json.dumps(m, ensure_ascii=False) + "\n")
with open(os.path.join(OUT, "region12_extra_landmarks.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["name", "type", "heritage", "official_neighborhood", "lat", "lon",
                "in_osm", "wikipedia", "image", "wikidata"])
    for m in marks:
        w.writerow([m["name"], m["types"], m["heritage"], m["official"], m["lat"], m["lon"],
                    "بله" if m["in_osm"] else "خیر", m["wikipedia"], m["image"], m["qid"]])

stats["sources"]["wikidata"] = {
    "items_in_bbox": len(items),
    "items_in_district": len(marks),
    "with_heritage": sum(1 for m in marks if m["heritage"]),
    "with_wikipedia": sum(1 for m in marks if m["wikipedia"]),
    "with_image": sum(1 for m in marks if m["image"]),
    "in_osm": sum(1 for m in marks if m["in_osm"]),
    "new_vs_osm": sum(1 for m in marks if not m["in_osm"]),
    "per_official": Counter(m["official"] for m in marks).most_common(),
    "license": "CC0",
}

stats["baseline_osm"] = {"records": len(osm),
                         "named": sum(1 for r in osm if r["has_name"] == "بله")}
with open(os.path.join(OUT, "region12_extra_stats.json"), "w") as f:
    json.dump(stats, f, ensure_ascii=False, indent=1)
print(json.dumps(stats["sources"], ensure_ascii=False)[:1200])
print("done")
