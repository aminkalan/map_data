"""Extract every tagged object inside Tehran municipality District 12.

Source: OpenStreetMap Tehran extract (data/tehran.osm.pbf).
District 12 boundary: OSM relation 6729112 (admin_level 9, "منطقه ۱۲ شهر تهران").
Neighbourhoods: OSM relations with admin_level 11 / place=neighbourhood.
Zones: OSM relations with admin_level 10 (ناحیه).

Outputs (data/d12/):
  boundary.wkt, boundary.geojson
  neighborhoods.json         polygons clipped to the district
  zones.json                 شهرداری zones (ناحیه) clipped to the district
  place_nodes.json           place=neighbourhood points (reference)
  raw_pois.jsonl             points, ways and relations with map tags
  raw_roads.jsonl            named street segments with geometry
  buildings.jsonl            building footprints with address/levels
  addresses.jsonl            address-only objects (no name, no POI tag)
"""
import json
import os
import osmium
from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.ops import polygonize, unary_union

from common12 import KEYS, hav, poly_area_m2, polygonal

PBF = "data/tehran.osm.pbf"
OUT = "data/d12"
DISTRICT_REL = 6729112
PLACES = {"neighbourhood", "quarter", "suburb", "city_district", "borough", "locality"}
SKIP_REL_TYPES = {"route", "route_master", "restriction", "associatedStreet",
                  "public_transport", "network", "bridge", "site"}

os.makedirs(OUT, exist_ok=True)


# ---------------------------------------------------------------- pass 1
rels = {}
place_nodes = {}


class RelScan(osmium.SimpleHandler):
    def relation(self, r):
        t = {k: v for k, v in r.tags}
        tagged = bool(t.get("name") or KEYS & set(t))
        keep = (r.id == DISTRICT_REL
                or t.get("admin_level") in ("10", "11")
                or t.get("place") in PLACES
                or (tagged and t.get("type") not in SKIP_REL_TYPES))
        if not keep:
            return
        members = [(m.ref, m.role) for m in r.members if m.type == "w"]
        if not members:
            return
        rels[r.id] = {"tags": t, "members": members}


RelScan().apply_file(PBF, locations=False)
print("relations kept:", len(rels))
need_ways = {w for v in rels.values() for w, _ in v["members"]}


# ---------------------------------------------------------------- pass 2
waypts = {}


class GeomPass(osmium.SimpleHandler):
    def way(self, w):
        if w.id not in need_ways:
            return
        pts = []
        for n in w.nodes:
            try:
                loc = n.location
                if loc.valid():
                    pts.append((round(loc.lon, 7), round(loc.lat, 7)))
            except Exception:
                pass
        if len(pts) >= 2:
            waypts[w.id] = pts


GeomPass().apply_file(PBF, locations=True)
print("boundary/relation ways:", len(waypts))


def build_geom(rel):
    rings, inner = [], []
    for wid, role in rel["members"]:
        pts = waypts.get(wid)
        if not pts or len(pts) < 2:
            continue
        (inner if role == "inner" else rings).append(LineString(pts))
    if not rings:
        return None
    polys = list(polygonize(unary_union(rings)))
    if not polys:
        hull = unary_union(rings).convex_hull
        polys = [hull] if hull.geom_type == "Polygon" else []
    if not polys:
        return None
    geom = unary_union(polys)
    if inner:
        cut = list(polygonize(unary_union(inner)))
        if cut:
            geom = geom.difference(unary_union(cut))
    geom = polygonal(geom)
    if geom is not None and not geom.is_valid:
        geom = polygonal(geom.buffer(0))
    return geom


district = build_geom(rels[DISTRICT_REL])
if district is None or district.is_empty:
    raise SystemExit("could not build District 12 boundary")
if district.geom_type == "MultiPolygon":
    district = max(district.geoms, key=lambda g: g.area)
print("district area km2:", round(poly_area_m2(district) / 1e6, 3))

open(os.path.join(OUT, "boundary.wkt"), "w").write(district.wkt)
json.dump({"type": "Feature",
           "properties": {"name": "منطقه ۱۲ شهرداری تهران",
                          "osm_id": "relation/%d" % DISTRICT_REL, "admin_level": "9"},
           "geometry": mapping(district)},
          open(os.path.join(OUT, "boundary.geojson"), "w"), ensure_ascii=False)

zones, neigh = [], []
for rid, rel in rels.items():
    t = rel["tags"]
    is_zone = t.get("admin_level") == "10"
    if not (is_zone or t.get("admin_level") == "11" or t.get("place") in PLACES):
        continue
    if t.get("place") in ("suburb", "city_district", "borough", "locality") and t.get("admin_level") != "11":
        continue
    g = build_geom(rel)
    if g is None or not district.intersects(g):
        continue
    whole = g
    g = polygonal(g.intersection(district))
    if g is None or poly_area_m2(g) < 20000:
        continue
    if g.geom_type == "MultiPolygon":
        g = max(g.geoms, key=lambda p: p.area)
    name = t.get("name") or t.get("name:en") or ("relation/%d" % rid)
    item = {"osm_id": "relation/%d" % rid, "name": name,
            "name_en": t.get("name:en", ""), "level": t.get("admin_level", ""),
            "place": t.get("place", ""), "wkt": g.wkt,
            "area_km2": round(poly_area_m2(g) / 1e6, 4),
            "centroid": [round(g.centroid.x, 6), round(g.centroid.y, 6)],
            "popup": [round(g.representative_point().x, 6),
                      round(g.representative_point().y, 6)]}
    if is_zone:
        if g.area / whole.area >= 0.5:
            zones.append(item)
    else:
        neigh.append(item)
zones.sort(key=lambda d: d["name"])
neigh.sort(key=lambda d: -d["area_km2"])
json.dump(zones, open(os.path.join(OUT, "zones.json"), "w"), ensure_ascii=False, indent=1)
json.dump(neigh, open(os.path.join(OUT, "neighborhoods.json"), "w"), ensure_ascii=False, indent=1)

cover = None
if neigh:
    from shapely import wkt as swkt
    cover = unary_union([swkt.loads(n["wkt"]) for n in neigh])
cov = (cover.intersection(district).area / district.area * 100) if cover is not None else 0
print("zones:", len(zones), "| neighbourhoods:", len(neigh),
      "| polygon coverage: %.1f%%" % cov)
for n in neigh:
    print("  ", n["name"], "|", n["osm_id"], "|", n["area_km2"], "km2")


# ---------------------------------------------------------------- pass 3
pois = open(os.path.join(OUT, "raw_pois.jsonl"), "w")
roads = open(os.path.join(OUT, "raw_roads.jsonl"), "w")
buildings = open(os.path.join(OUT, "buildings.jsonl"), "w")
addresses = open(os.path.join(OUT, "addresses.jsonl"), "w")
cnt = {"poi": 0, "road": 0, "building": 0, "address": 0, "place": 0}


def emit(fh, tags, osm_id, lon, lat, extra=None):
    rec = dict(tags)
    rec["__osm"] = osm_id
    rec["__lon"] = round(lon, 7)
    rec["__lat"] = round(lat, 7)
    if extra:
        rec.update(extra)
    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def closed(pts):
    return len(pts) >= 4 and pts[0] == pts[-1]


class Extract(osmium.SimpleHandler):
    def node(self, n):
        try:
            lon, lat = n.location.lon, n.location.lat
        except Exception:
            return
        if not district.contains(Point(lon, lat)):
            return
        t = {k: v for k, v in n.tags}
        if not t:
            return
        if t.get("place") in PLACES:
            place_nodes[n.id] = {"name": t.get("name", ""), "name_en": t.get("name:en", ""),
                                 "place": t["place"], "lon": round(lon, 7),
                                 "lat": round(lat, 7)}
            cnt["place"] += 1
        if t.get("name") or KEYS & set(t):
            emit(pois, t, "node/%d" % n.id, lon, lat)
            cnt["poi"] += 1
        elif t.get("addr:housenumber") or t.get("addr:street"):
            emit(addresses, t, "node/%d" % n.id, lon, lat)
            cnt["address"] += 1

    def way(self, w):
        t = {k: v for k, v in w.tags}
        if not t:
            return
        pts = []
        for n in w.nodes:
            try:
                loc = n.location
                if loc.valid():
                    pts.append((round(loc.lon, 7), round(loc.lat, 7)))
            except Exception:
                pass
        if len(pts) < 2:
            return
        if not any(district.contains(Point(p)) for p in pts):
            return

        if (t.get("highway") and t.get("name")
                and t.get("highway") != "busway" and t.get("service") != "bus"):
            length = sum(hav(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            inside = sum(1 for p in pts if district.contains(Point(p)))
            if not district.contains(Point(pts[len(pts) // 2])):
                if inside == 0:
                    return
            emit(roads, t, "way/%d" % w.id, 0, 0,
                 {"__length_m": round(length),
                  "__coords": pts if len(pts) <= 400 else pts[:400],
                  "__lon": round(sum(p[0] for p in pts) / len(pts), 7),
                  "__lat": round(sum(p[1] for p in pts) / len(pts), 7)})
            cnt["road"] += 1

        is_poi = bool(t.get("name") or KEYS & set(t))
        # a road is a street, not a place: it goes to the streets dataset only
        if t.get("highway") and not ((KEYS - {"highway"}) & set(t)):
            is_poi = False
        # an unnamed plain building is a footprint, not a place
        if t.get("building") and not t.get("name") and not ((KEYS - {"building"}) & set(t)):
            is_poi = False
        is_building = bool(t.get("building")) or t.get("building:part")
        lon = lat = area = None
        if closed(pts):
            try:
                g = Polygon(pts)
                if not g.is_valid:
                    g = g.buffer(0)
                if not g.is_empty and g.geom_type == "Polygon":
                    c = g.representative_point()
                    lon, lat = c.x, c.y
                    area = round(poly_area_m2(g))
            except Exception:
                pass
        if lon is None:
            lon = sum(p[0] for p in pts) / len(pts)
            lat = sum(p[1] for p in pts) / len(pts)
        if not district.contains(Point(lon, lat)):
            return

        if is_poi:
            extra = {"__area_m2": area} if area else {}
            emit(pois, t, "way/%d" % w.id, lon, lat, extra)
            cnt["poi"] += 1

        if is_building:
            rec = {"__osm": "way/%d" % w.id, "__lon": round(lon, 7), "__lat": round(lat, 7),
                   "name": t.get("name", ""), "building": t.get("building", ""),
                   "building:levels": t.get("building:levels", ""),
                   "addr:street": t.get("addr:street", ""),
                   "addr:housenumber": t.get("addr:housenumber", ""),
                   "addr:postcode": t.get("addr:postcode", ""),
                   "amenity": t.get("amenity", ""), "shop": t.get("shop", ""),
                   "area_m2": area if area else ""}
            buildings.write(json.dumps(rec, ensure_ascii=False) + "\n")
            cnt["building"] += 1

        if not is_poi and (t.get("addr:housenumber") or t.get("addr:street")):
            emit(addresses, t, "way/%d" % w.id, lon, lat,
                 {"__area_m2": area} if area else {})
            cnt["address"] += 1

    def relation(self, r):
        if r.id not in rels or r.id == DISTRICT_REL:
            return
        t = rels[r.id]["tags"]
        if t.get("admin_level") in ("10", "11") or t.get("place") in PLACES:
            return
        pts = [p for w, role in rels[r.id]["members"] if w in waypts for p in waypts[w]]
        if len(pts) < 2:
            return
        lon = sum(p[0] for p in pts) / len(pts)
        lat = sum(p[1] for p in pts) / len(pts)
        if not district.contains(Point(lon, lat)):
            return
        emit(pois, t, "relation/%d" % r.id, lon, lat)
        cnt["poi"] += 1


Extract().apply_file(PBF, locations=True)
for fh in (pois, roads, buildings, addresses):
    fh.close()
print("inside district:", cnt)

places = [dict(v, osm_id="node/%d" % k) for k, v in place_nodes.items()]
json.dump(places, open(os.path.join(OUT, "place_nodes.json"), "w"), ensure_ascii=False, indent=1)
print("place nodes in district:", len(places))
