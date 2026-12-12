"""Build the District 12 datasets: neighbourhood assignment, dedupe, stats.

Input : data/d12/*  (from 09_extract12.py)
Output: out/region12_pois.csv, region12_streets.csv, region12_buildings.csv,
        region12_neighborhoods.csv, region12_addresses.csv,
        region12_pois.geojson, region12_neighborhoods.geojson, stats12.json
"""
import csv
import json
import os
from collections import Counter, defaultdict
from datetime import date
from shapely import wkt
from shapely.geometry import Point, mapping
from shapely.prepared import prep

from common12 import EXTRA_KEYS, classify, gname, hav, lab, poly_area_m2

SRC = "data/d12"
OUT = "out"
os.makedirs(OUT, exist_ok=True)

district = wkt.loads(open(os.path.join(SRC, "boundary.wkt")).read())
neigh = json.load(open(os.path.join(SRC, "neighborhoods.json")))
zones = json.load(open(os.path.join(SRC, "zones.json")))
places = json.load(open(os.path.join(SRC, "place_nodes.json")))
offmap = json.load(open(os.path.join(SRC, "official_neighborhoods.json")))
ALIAS = offmap["aliases"]
SUBS = [o for o in offmap["official"] if o.get("anchor")]

for n in neigh:
    n["geom"] = wkt.loads(n["wkt"])
    n["prep"] = prep(n["geom"])
for z in zones:
    z["geom"] = wkt.loads(z["wkt"])
    z["prep"] = prep(z["geom"])

# smallest containing polygon first, so overlapping areas go to the specific one
neigh_by_size = sorted(neigh, key=lambda n: n["area_km2"])


def official_label(nm, lon, lat):
    """Official neighbourhood name: nearest historic anchor within its radius,
    else the OSM polygon name (with spelling aliases applied)."""
    base = ALIAS.get(nm, nm)
    best, bd = "", 1e9
    for s in SUBS:
        d = hav((lon, lat), tuple(s["anchor"]))
        if d <= s["radius_m"] and d < bd:
            best, bd = s["name"], d
    return best or base


def locate(lon, lat):
    p = Point(lon, lat)
    nm = ""
    for n in neigh_by_size:
        if n["prep"].contains(p):
            nm = n["name"]
            break
    if not nm:
        best, dist = "", 1e9
        for n in neigh:
            d = n["geom"].distance(p)
            if d < dist:
                best, dist = n["name"], d
        if dist <= 0.004:  # ~400 m
            nm = best
    zn = ""
    for z in zones:
        if z["prep"].contains(p):
            zn = z["name"]
            break
    return nm, zn


# ---------------------------------------------------------------- POIs
rows = []
for line in open(os.path.join(SRC, "raw_pois.jsonl")):
    t = json.loads(line)
    lon, lat = t["__lon"], t["__lat"]
    if not district.contains(Point(lon, lat)):
        continue
    group, sub = classify(t)
    name = gname(t)
    nm, zn = locate(lon, lat)
    row = {
        "osm_id": t["__osm"], "name": name, "name_en": t.get("name:en", ""),
        "group": group, "category": lab(sub), "category_raw": sub or "",
        "neighborhood": nm, "neighborhood_official": official_label(nm, lon, lat),
        "zone": zn,
        "lat": round(lat, 7), "lon": round(lon, 7),
        "has_name": "بله" if name else "خیر",
    }
    for k in EXTRA_KEYS:
        if k in ("name:en", "name:fa"):
            continue
        row[k] = t.get(k, "")
    row["area_m2"] = t.get("__area_m2", "")
    used = set(EXTRA_KEYS) | {"__osm", "__lon", "__lat", "__area_m2", "name"}
    row["other_tags"] = "; ".join(f"{k}={v}" for k, v in sorted(t.items()) if k not in used)
    rows.append(row)

print("raw records inside:", len(rows))


# de-duplicate node/way/relation copies of the same place (same name+type, <60 m)
def dedupe(items):
    grid = defaultdict(list)
    kept = []
    rank = {"relation": 3, "way": 2, "node": 1}
    for r in items:
        if not r["name"]:
            kept.append(r)
            continue
        cx, cy = int(r["lon"] * 1000), int(r["lat"] * 1000)
        dup = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for p in grid.get((cx + dx, cy + dy), []):
                    if (p["name"] == r["name"] and p["category_raw"] == r["category_raw"]
                            and hav((p["lon"], p["lat"]), (r["lon"], r["lat"])) <= 60):
                        dup = p
                        break
                if dup:
                    break
            if dup:
                break
        if dup is None:
            grid[(cx, cy)].append(r)
            kept.append(r)
        else:
            rk = rank.get(r["osm_id"].split("/")[0], 0)
            pk = rank.get(dup["osm_id"].split("/")[0], 0)
            if (len(r["other_tags"]), rk) > (len(dup["other_tags"]), pk):
                dup.clear()
                dup.update(r)
    return kept


rows = dedupe(rows)
print("after dedupe:", len(rows))

GROUPS = [g for g, _ in Counter(r["group"] for r in rows).most_common()]
rows.sort(key=lambda r: (GROUPS.index(r["group"]), r["category"], r["name"]))


# ---------------------------------------------------------------- streets
streets = []
for line in open(os.path.join(SRC, "raw_roads.jsonl")):
    t = json.loads(line)
    pts = t.get("__coords") or []
    if len(pts) < 2:
        continue
    inside = [p for p in pts if district.contains(Point(p))]
    mid = pts[len(pts) // 2]
    if not inside:
        continue
    ln = t.get("__length_m", 0)
    if not district.contains(Point(mid)):
        ln = round(ln * len(inside) / len(pts))
        mid = inside[len(inside) // 2]
    nm, zn = locate(mid[0], mid[1])
    streets.append({"name": t.get("name", ""), "name_en": t.get("name:en", ""),
                    "type": lab(t.get("highway", "")), "highway": t.get("highway", ""),
                    "neighborhood": nm,
                    "neighborhood_official": official_label(nm, mid[0], mid[1]),
                    "zone": zn,
                    "length_m": ln, "lanes": t.get("lanes", ""),
                    "surface": t.get("surface", ""), "oneway": t.get("oneway", ""),
                    "maxspeed": t.get("maxspeed", ""), "bridge": t.get("bridge", ""),
                    "tunnel": t.get("tunnel", ""), "osm_id": t["__osm"],
                    "lat": round(mid[1], 7), "lon": round(mid[0], 7),
                    "coords": pts})
streets.sort(key=lambda s: -s["length_m"])
print("street segments:", len(streets))


# ---------------------------------------------------------------- buildings
buildings = []
for line in open(os.path.join(SRC, "buildings.jsonl")):
    t = json.loads(line)
    nm, zn = locate(t["__lon"], t["__lat"])
    t["neighborhood"] = nm
    t["neighborhood_official"] = official_label(nm, t["__lon"], t["__lat"])
    t["zone"] = zn
    buildings.append(t)
print("buildings:", len(buildings))


# ---------------------------------------------------------------- addresses
addresses = []
for line in open(os.path.join(SRC, "addresses.jsonl")):
    t = json.loads(line)
    nm, zn = locate(t["__lon"], t["__lat"])
    t["neighborhood"] = nm
    t["neighborhood_official"] = official_label(nm, t["__lon"], t["__lat"])
    t["zone"] = zn
    addresses.append(t)
print("address points:", len(addresses))


# ---------------------------------------------------------------- stats
gcount = Counter(r["group"] for r in rows)
ccount = Counter((r["group"], r["category"]) for r in rows if r["category"])
street_len = defaultdict(int)
street_cnt = Counter()
for s in streets:
    street_len[s["name"]] += s["length_m"]
    street_cnt[s["name"]] += 1

nstats = []
for n in neigh:
    sel = [r for r in rows if r["neighborhood"] == n["name"]]
    sts = [s for s in streets if s["neighborhood"] == n["name"]]
    nstats.append({
        "name": n["name"], "name_en": n["name_en"], "osm_id": n["osm_id"],
        "area_km2": n["area_km2"],
        "pois": len(sel),
        "named": sum(1 for r in sel if r["name"]),
        "density": round(len(sel) / n["area_km2"]) if n["area_km2"] else 0,
        "streets": len(sts),
        "street_km": round(sum(s["length_m"] for s in sts) / 1000, 2),
        "top_cats": Counter(r["category"] for r in sel if r["category"]).most_common(4),
        "groups": {g: sum(1 for r in sel if r["group"] == g) for g in GROUPS},
    })
nstats.sort(key=lambda d: -d["pois"])

zstats = []
for z in zones:
    sel = [r for r in rows if r["zone"] == z["name"]]
    sts = [s for s in streets if s["zone"] == z["name"]]
    zstats.append({"name": z["name"], "area_km2": z["area_km2"],
                   "pois": len(sel), "named": sum(1 for r in sel if r["name"]),
                   "streets": len(sts),
                   "street_km": round(sum(s["length_m"] for s in sts) / 1000, 2),
                   "top_cats": Counter(r["category"] for r in sel if r["category"]).most_common(3)})
zstats.sort(key=lambda d: d["name"])

# official neighbourhoods (13 OSM polygons + 7 historic names)
oster = []
for o in offmap["official"]:
    sel = [r for r in rows if r["neighborhood_official"] == o["name"]]
    sts = [s for s in streets if s["neighborhood_official"] == o["name"]]
    poly = next((n for n in neigh if ALIAS.get(n["name"], n["name"]) == o["name"]), None)
    area = poly["area_km2"] if poly else None
    oster.append({
        "name": o["name"], "name_en": o["name_en"], "kind": o["kind"],
        "parent": o.get("parent", ""), "anchor": o.get("anchor"),
        "radius_m": o.get("radius_m"), "source": o.get("source", ""),
        "osm_id": poly["osm_id"] if poly else "", "area_km2": area,
        "pois": len(sel), "named": sum(1 for r in sel if r["name"]),
        "density": round(len(sel) / area) if area else 0,
        "streets": len(sts), "street_km": round(sum(s["length_m"] for s in sts) / 1000, 2),
        "top_cats": Counter(r["category"] for r in sel if r["category"]).most_common(4),
        "groups": {g: sum(1 for r in sel if r["group"] == g) for g in GROUPS},
    })
oster.sort(key=lambda d: -d["pois"])

GENERIC = {"اول", "دوم", "سوم", "چهارم", "پنجم", "ششم", "هفتم", "هشتم", "نهم",
           "دهم", "یازدهم", "دوازدهم", "سیزدهم", "چهاردهم", "مسیر اتوبوس"}
rank_len = {n: l for n, l in street_len.items() if n and n not in GENERIC}

unknown = sum(1 for r in rows if not r["neighborhood"])
stats = {
    "district": "منطقه ۱۲ شهرداری تهران",
    "district_area_km2": round(poly_area_m2(district) / 1e6, 3),
    "generated": date.today().isoformat(),
    "source": "OpenStreetMap — Tehran extract, 2026-12-05",
    "boundary_osm": "relation/6729112",
    "total": len(rows),
    "named": sum(1 for r in rows if r["name"]),
    "groups": dict(gcount.most_common()),
    "cats": [{"group": g, "cat": c, "n": n} for (g, c), n in ccount.most_common()],
    "streets": len(streets),
    "street_names": len([k for k in street_len if k]),
    "street_km": round(sum(s["length_m"] for s in streets) / 1000, 2),
    "buildings": len(buildings),
    "buildings_with_addr": sum(1 for b in buildings if b.get("addr:housenumber")),
    "addresses": len(addresses),
    "with_phone": sum(1 for r in rows if r["phone"] or r["contact:phone"] or r["mobile"]),
    "with_web": sum(1 for r in rows if r["website"] or r["contact:website"]),
    "with_hours": sum(1 for r in rows if r["opening_hours"]),
    "with_addr": sum(1 for r in rows if r["addr:street"]),
    "with_postcode": sum(1 for r in rows if r["addr:postcode"]),
    "with_wiki": sum(1 for r in rows if r["wikipedia"] or r["wikidata"]),
    "unassigned": unknown,
    "neighborhoods": nstats,
    "official": len(oster),
    "official_total": sum(o["pois"] for o in oster),
    "official_with_polygon": sum(1 for o in oster if o["osm_id"]),
    "official_missing_polygon": [o["name"] for o in oster if not o["osm_id"]],
    "official_neighborhoods": oster,
    "zones": zstats,
    "place_nodes": places,
    "top_streets": sorted(rank_len.items(), key=lambda x: -x[1])[:30],
}
json.dump(stats, open(os.path.join(OUT, "stats12.json"), "w"), ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- CSV
TOP = ["name", "name_en", "group", "category", "category_raw", "neighborhood",
       "neighborhood_official", "zone",
       "lat", "lon", "has_name", "addr:street", "addr:housenumber", "addr:postcode",
       "phone", "mobile", "contact:phone", "website", "contact:website", "email",
       "contact:email", "opening_hours", "operator", "brand", "cuisine", "capacity",
       "wheelchair", "religion", "denomination", "healthcare:speciality", "beds",
       "description", "wikipedia", "wikidata", "internet_access", "outdoor_seating",
       "takeaway", "delivery", "level", "building:levels", "area_m2", "osm_id", "other_tags"]

with open(os.path.join(OUT, "region12_pois.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=TOP, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)

SCOLS = ["name", "name_en", "type", "highway", "neighborhood", "neighborhood_official",
         "zone", "length_m",
         "lanes", "surface", "oneway", "maxspeed", "bridge", "tunnel", "lat", "lon", "osm_id"]
with open(os.path.join(OUT, "region12_streets.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=SCOLS, extrasaction="ignore")
    w.writeheader()
    w.writerows(streets)

BCOLS = ["name", "building", "building:levels", "neighborhood", "neighborhood_official",
         "zone", "addr:street",
         "addr:housenumber", "addr:postcode", "amenity", "shop", "area_m2", "lat", "lon", "osm_id"]
with open(os.path.join(OUT, "region12_buildings.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=BCOLS, extrasaction="ignore")
    w.writeheader()
    for b in buildings:
        b2 = dict(b)
        b2["lat"] = b2.pop("__lat")
        b2["lon"] = b2.pop("__lon")
        w.writerow(b2)

with open(os.path.join(OUT, "region12_neighborhoods.csv"), "w", newline="", encoding="utf-8-sig") as f:
    cols = ["name", "name_en", "osm_id", "area_km2", "pois", "named", "density",
            "streets", "street_km"] + ["group:" + g for g in GROUPS]
    w = csv.writer(f)
    w.writerow(cols)
    for n in nstats:
        w.writerow([n["name"], n["name_en"], n["osm_id"], n["area_km2"], n["pois"],
                    n["named"], n["density"], n["streets"], n["street_km"]]
                                       + [n["groups"].get(g, 0) for g in GROUPS])

with open(os.path.join(OUT, "region12_official_neighborhoods.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    cols = ["name", "name_en", "kind", "parent", "osm_id", "area_km2", "pois", "named",
            "density", "streets", "street_km"] + ["group:" + g for g in GROUPS]
    w = csv.writer(f)
    w.writerow(cols)
    for o in oster:
        w.writerow([o["name"], o["name_en"], o["kind"], o["parent"], o["osm_id"],
                    o["area_km2"] or "", o["pois"], o["named"], o["density"],
                    o["streets"], o["street_km"]]
                   + [o["groups"].get(g, 0) for g in GROUPS])


ACOLS = ["name", "addr:street", "addr:housenumber", "addr:postcode", "neighborhood",
         "neighborhood_official", "zone", "lat", "lon", "osm_id"]
with open(os.path.join(OUT, "region12_addresses.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=ACOLS, extrasaction="ignore")
    w.writeheader()
    for a in addresses:
        a2 = dict(a)
        a2["lat"] = a2.pop("__lat", "")
        a2["lon"] = a2.pop("__lon", "")
        w.writerow(a2)

# ---------------------------------------------------------------- GeoJSON
feats = [{"type": "Feature",
          "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
          "properties": {k: r.get(k, "") for k in
                         ("name", "name_en", "group", "category", "category_raw",
                          "neighborhood", "neighborhood_official", "zone", "phone",
                          "website", "opening_hours",
                          "addr:street", "addr:housenumber", "osm_id")}}
         for r in rows]
feats.append({"type": "Feature", "geometry": mapping(district),
              "properties": {"name": "منطقه ۱۲ شهرداری تهران", "kind": "boundary"}})
json.dump({"type": "FeatureCollection", "features": feats},
          open(os.path.join(OUT, "region12_pois.geojson"), "w"), ensure_ascii=False)

nfeats = [{"type": "Feature", "geometry": mapping(n["geom"]),
           "properties": {"name": n["name"], "name_en": n["name_en"],
                          "osm_id": n["osm_id"], "area_km2": n["area_km2"],
                          "pois": next(s["pois"] for s in nstats if s["name"] == n["name"])}}
          for n in neigh]
json.dump({"type": "FeatureCollection", "features": nfeats},
          open(os.path.join(OUT, "region12_neighborhoods.geojson"), "w"), ensure_ascii=False)

with open(os.path.join(OUT, "region12_neighborhood_mapping.csv"), "w", newline="",
          encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["محله رسمی", "نام لاتین", "نوع", "محدوده OSM میزبان", "عرض نقطه شاخص",
                "طول نقطه شاخص", "شعاع (متر)", "شاهد مکانی", "شناسه OSM", "رکورد"])
    for o in oster:
        w.writerow([o["name"], o["name_en"], o["kind"], o["parent"],
                    o["anchor"][1] if o["anchor"] else "",
                    o["anchor"][0] if o["anchor"] else "",
                    o["radius_m"] or "", o["source"], o["osm_id"], o["pois"]])

print(json.dumps({k: v for k, v in stats.items()
                  if k not in ("cats", "top_streets", "neighborhoods", "zones", "place_nodes",
                               "official_neighborhoods")},
                 ensure_ascii=False, indent=1))
print("neighbourhood tops:", [(n["name"], n["pois"]) for n in nstats])
