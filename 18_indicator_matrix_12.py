#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Indicator matrix for social status, cultural status and deprivation,
region 12, Tehran. Built only from files already in out/.

Outputs:
  out/region12_indicator_definitions.csv  (one row per indicator)
  out/region12_indicator_matrix.csv       (20 mahalles x indicators)
  out/region12_indices_summary.csv        (composite scores, 0-100, rank)
"""
import csv, json, math, os
from statistics import median

OUT = "out"
DIMS = ("cultural", "social", "deprivation")

# ---------------------------------------------------------------- definitions
# id, dim, label, definition, source, current column / needed dataset,
# direction (+ = higher means better status; for deprivation + = more deprived),
# weight, available_now
DEFS = [
    # ---------------- cultural (sum 1.00)
    ("c1", "cultural", "Heritage sites per km2",
     "National-register and Wikidata heritage places per km2",
     "Wikidata / national register (out/region12_neighborhood_profile.csv)",
     "profile: 'ثبت ملی' / area_km2", "+", 0.14, "yes"),
    ("c2", "cultural", "Wikipedia-notable places per km2",
     "Places with a Wikipedia article per km2",
     "Wikipedia / Wikidata (out/region12_neighborhood_profile.csv)",
     "profile: 'مقاله ویکی‌پدیا' / area_km2", "+", 0.10, "yes"),
    ("c3", "cultural", "Cultural venues per km2",
     "Cinema, theatre, culture house, art centre, event hall, library, artwork per km2",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.category in cultural set / area_km2", "+", 0.14, "yes"),
    ("c4", "cultural", "Museums and attractions per km2",
     "Museum, visitor attraction, monument, tomb, castle, zoo, aquarium per km2",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.category in attraction set / area_km2", "+", 0.10, "yes"),
    ("c5", "cultural", "Cultural POI share (%)",
     "Share of all POIs that are cultural venues or attractions",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.group / pois", "+", 0.08, "yes"),
    ("c6", "cultural", "Places of worship per km2",
     "Mosques, churches and other places of worship per km2 (community anchor)",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.group = 'مذهبی' / area_km2", "+", 0.09, "yes"),
    ("c7", "cultural", "Tourism and accommodation share (%)",
     "Share of POIs in tourism or accommodation groups",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.group in ('گردشگری','اقامت') / pois", "+", 0.05, "yes"),
    ("c8", "cultural", "Heritage sites with photo (%)",
     "Share of heritage sites that have a Wikimedia image (documentation level)",
     "Wikimedia Commons / Wikidata (out/region12_extra_landmarks.csv)",
     "landmarks.image not empty / landmarks.heritage not empty", "+", 0.05, "yes"),
    ("c9", "cultural", "Cultural participation per 1,000 residents",
     "Yearly visits to cultural venues per 1,000 residents",
     "Ministry of Culture and Islamic Guidance / city survey",
     "NEEDED: participation counts per mahalle", "+", 0.10, "no"),
    ("c10", "cultural", "Libraries and bookshops per 10,000 residents",
     "Public libraries plus bookshops per 10,000 residents",
     "GIS repo library layer + OSM bookshops + population",
     "(libraries + bookshops) / population * 10,000", "+", 0.05, "yes"),
    ("c11", "cultural", "Cultural budget per capita",
     "Municipal culture and heritage budget per resident",
     "District 12 municipality budget",
     "NEEDED: budget lines per mahalle", "+", 0.05, "no"),
    ("c12", "cultural", "Heritage buildings in good condition (%)",
     "Share of registered heritage buildings rated sound",
     "Cultural Heritage Directorate inspection",
     "NEEDED: condition survey per building", "+", 0.05, "no"),

    # ---------------- social (sum 1.00)
    ("s1", "social", "Education facilities per km2",
     "Schools, colleges and universities per km2",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.group = 'آموزش' / area_km2", "+", 0.14, "yes"),
    ("s2", "social", "Health facilities per km2",
     "Hospitals, clinics, pharmacies and labs per km2",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.group = 'سلامت و درمان' / area_km2", "+", 0.14, "yes"),
    ("s3", "social", "400 m access to key services (%)",
     "Share of area within 400 m of school, pharmacy, park and bakery",
     "OSM (out/region12_access.csv)",
     "access.any_pct_400", "+", 0.14, "yes"),
    ("s4", "social", "Walkability index",
     "Combined walk network, intersection and service proximity score",
     "OSM (out/region12_walkability.csv)",
     "walkability.walkability_index", "+", 0.10, "yes"),
    ("s5", "social", "Service density per km2",
     "All service POIs per km2",
     "OSM (out/region12_gap.csv)",
     "gap.service_per_km2", "+", 0.10, "yes"),
    ("s6", "social", "Public and financial services per km2",
     "Public administration, bank, post, police, utilities per km2",
     "OpenStreetMap (out/region12_pois.csv)",
     "pois.group in ('اداری و عمومی','خدمات شهری و مالی') / area_km2", "+", 0.08, "yes"),
    ("s7", "social", "Social facilities per 10,000 residents",
     "Kindergartens, elderly care and social facilities per 10,000 residents",
     "OSM social POIs + population",
     "social POIs / population * 10,000", "+", 0.05, "yes"),
    ("s8", "social", "Residential density (residents/km2)",
     "Residents per km2 (urban social density)",
     "Census zones in the GIS repository (Population/population.shp)",
     "population / area_km2", "+", 0.05, "yes"),
    ("s9", "social", "Working-age share (%)",
     "Share of residents aged 15-64",
     "Census 1395, Statistics Centre of Iran",
     "NEEDED: age structure by mahalle", "+", 0.05, "no"),
    ("s10", "social", "Social trust index",
     "Survey score of trust in neighbours and local institutions",
     "City social survey / university panel",
     "NEEDED: survey sample by mahalle", "+", 0.05, "no"),
    ("s11", "social", "Volunteer participation (%)",
     "Share of residents in local associations or volunteer work",
     "City social survey / NGO registry",
     "NEEDED: survey or registry by mahalle", "+", 0.05, "no"),
    ("s12", "social", "Voter turnout (%)",
     "Turnout in the last local or national election",
     "Ministry of Interior, per polling station",
     "NEEDED: polling-station results mapped to mahalle", "+", 0.05, "no"),

    # ---------------- deprivation (sum 1.00)
    ("d1", "deprivation", "Service gap score",
     "Composite service gap score (higher = fewer services nearby)",
     "OSM (out/region12_gap.csv)",
     "gap.gap_score", "+", 0.13, "yes"),
    ("d2", "deprivation", "Low service density",
     "All service POIs per km2, reversed (low density = deprived)",
     "OSM (out/region12_gap.csv)",
     "gap.service_per_km2 (sign -)", "-", 0.09, "yes"),
    ("d3", "deprivation", "Low walkability",
     "Walkability index, reversed (low walkability = deprived)",
     "OSM (out/region12_walkability.csv)",
     "walkability.walkability_index (sign -)", "-", 0.08, "yes"),
    ("d4", "deprivation", "Dead-end street length (%)",
     "Share of street length that ends in a dead end",
     "OSM (out/region12_network_quality.csv)",
     "network_quality.dead_end_length_pct", "+", 0.07, "yes"),
    ("d5", "deprivation", "Unemployment rate (%)",
     "Share of the census population recorded as without work",
     "Census zones in the GIS repository (Population/population.shp)",
     "POP_NOWORK / (POP_WORKER + POP_NOWORK) * 100", "+", 0.12, "yes"),
    ("d6", "deprivation", "Illiteracy rate (%)",
     "Share of residents aged 6+ who cannot read and write",
     "Census zones in the GIS repository (Population/population.shp)",
     "1 - POP_LITRAC / POP_OVER6", "+", 0.10, "yes"),
    ("d7", "deprivation", "Adults without a diploma (%)",
     "Share of residents aged 20+ without a high-school diploma",
     "Census 1395, Statistics Centre of Iran",
     "NEEDED: education by mahalle", "+", 0.08, "no"),
    ("d8", "deprivation", "Overcrowding (persons per room)",
     "Mean number of residents per habitable room",
     "Census 1395, Statistics Centre of Iran",
     "NEEDED: housing by mahalle", "+", 0.08, "no"),
    ("d9", "deprivation", "Households without a car (%)",
     "Share of households that own no private car",
     "Census 1395, Statistics Centre of Iran",
     "NEEDED: household assets by mahalle", "+", 0.06, "no"),
    ("d10", "deprivation", "Old or deteriorated fabric (%)",
     "Share of the mahalle area inside the deteriorated-fabric boundary",
     "GIS repository (منطقه 12/Farsude.shp)",
     "farsude area / mahalle area * 100", "+", 0.10, "yes"),
    ("d11", "deprivation", "Dependency ratio",
     "Residents under 15 and over 64 per 100 residents aged 15-64",
     "Census 1395, Statistics Centre of Iran",
     "NEEDED: age structure by mahalle", "+", 0.05, "no"),
    ("d12", "deprivation", "Homes without piped water (%)",
     "Share of dwellings without piped water",
     "Census 1395, Statistics Centre of Iran",
     "NEEDED: housing by mahalle", "+", 0.04, "no"),
]

# ---------------------------------------------------------------- helpers
def norm(s):
    return (s or "").replace("\u200c", "").replace(" ", "").strip()

def fnum(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None

def read_csv(name):
    with open(os.path.join(OUT, name), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def zrobust(values):
    """median/MAD z-score, clipped to +-3; falls back to std when MAD = 0."""
    xs = [v for v in values if v is not None]
    if len(xs) < 3:
        return {i: None for i in range(len(values))}
    med = median(xs)
    mad = median([abs(x - med) for x in xs])
    scale = 1.4826 * mad
    if scale == 0:
        mean = sum(xs) / len(xs)
        var = sum((x - mean) ** 2 for x in xs) / len(xs)
        scale = math.sqrt(var) or 1.0
    return {i: None if v is None else max(-3.0, min(3.0, (v - med) / scale))
            for i, v in enumerate(values)}

# ---------------------------------------------------------------- load
official = read_csv("region12_official_neighborhoods.csv")
profile = {norm(r["محله"]): r for r in read_csv("region12_neighborhood_profile.csv")}
access = {norm(r["area"]): r for r in read_csv("region12_access.csv") if r["level"] in ("11", "محله")}
gap = {norm(r["neighbourhood"]): r for r in read_csv("region12_gap.csv")}
walk = {norm(r["neighbourhood"]): r for r in read_csv("region12_walkability.csv")}
net = {norm(r["neighbourhood"]): r for r in read_csv("region12_network_quality.csv")}
pois = read_csv("region12_pois.csv")
landmarks = read_csv("region12_extra_landmarks.csv")
mapping = {norm(r["محله رسمی"]): fnum(r["شعاع (متر)"]) for r in read_csv("region12_neighborhood_mapping.csv")}


def opt_csv(name):
    path = os.path.join(OUT, name)
    return read_csv(name) if os.path.exists(path) else []


pop = {norm(r["mahalle"]): r for r in opt_csv("region12_population_mahalle.csv")}
gis = {norm(r["mahalle"]): r for r in opt_csv("region12_gis_repo_mahalle.csv")}


def gnum(nm, key):
    row = gis.get(nm, {})
    return fnum(row.get(key, ""))

CULT_VENUE = {"سینما", "تئاتر", "فرهنگسرا", "مرکز هنری", "سالن رویداد", "کتابخانه", "اثر هنری"}
CULT_ATTRACT = {"موزه", "جاذبه گردشگری", "یادمان", "یادبود", "چشم‌انداز", "tomb", "castle",
                "manor", "باغ‌وحش", "آکواریوم"}

names = [r["name"] for r in official]
by_norm = {norm(r["name"]): r for r in official}

# per-mahalle counts from POIs
cnt = {n: {"pois": 0, "venue": 0, "attract": 0, "worship": 0, "edu": 0,
           "health": 0, "pubfin": 0, "tour": 0, "book": 0, "library": 0,
           "social": 0} for n in names}
SOCIAL_CATS = {"مهدکودک", "خانه سالمندان", "social_facility", "childcare",
               "nursing_home", "مرکز اجتماعی"}
for p in pois:
    n = by_norm.get(norm(p["neighborhood_official"]))
    if not n:
        continue
    k = n["name"]
    c = cnt[k]
    c["pois"] += 1
    if p["category"] in CULT_VENUE:
        c["venue"] += 1
    if p["category"] in CULT_ATTRACT:
        c["attract"] += 1
    if p["group"] == "مذهبی":
        c["worship"] += 1
    if p["group"] == "آموزش":
        c["edu"] += 1
    if p["group"] == "سلامت و درمان":
        c["health"] += 1
    if p["group"] in ("اداری و عمومی", "خدمات شهری و مالی"):
        c["pubfin"] += 1
    if p["group"] in ("گردشگری", "اقامت"):
        c["tour"] += 1
    if norm(p["category"]) == "کتابفروشی":
        c["book"] += 1
    if p["category"] == "کتابخانه":
        c["library"] += 1
    if p["category"] in SOCIAL_CATS:
        c["social"] += 1

# heritage photo coverage per mahalle
photo = {n: [0, 0] for n in names}
for r in landmarks:
    n = by_norm.get(norm(r["official_neighborhood"]))
    if not n:
        continue
    if (r["heritage"] or "").strip():
        photo[n["name"]][1] += 1
        if (r["image"] or "").strip():
            photo[n["name"]][0] += 1

# ---------------------------------------------------------------- values
area, basis = {}, {}
for n in official:
    a = fnum(n["area_km2"])
    if a:
        area[n["name"]], basis[n["name"]] = a, "polygon_exact"
    else:
        r = mapping.get(norm(n["name"]))
        area[n["name"]] = round(math.pi * (r / 1000.0) ** 2, 4) if r else None
        basis[n["name"]] = "anchor_approx" if r else "none"

vals = {}  # (mahalle, indicator) -> value or None
for n in official:
    k, nm = n["name"], norm(n["name"])
    a = area[k]
    pr = profile.get(nm, {})
    c = cnt[k]
    pcount = c["pois"] or None
    def per_km2(x):
        return None if (a is None or x is None) else round(x / a, 3)
    def pct(x, d):
        return None if (not d or x is None) else round(100.0 * x / d, 2)
    ac, gp, wk, nt = access.get(nm, {}), gap.get(nm, {}), walk.get(nm, {}), net.get(nm, {})

    v = {
        "c1": per_km2(fnum(pr.get("ثبت ملی"))),
        "c2": per_km2(fnum(pr.get("مقاله ویکی‌پدیا"))),
        "c3": per_km2(c["venue"]),
        "c4": per_km2(c["attract"]),
        "c5": pct(c["venue"] + c["attract"], pcount),
        "c6": per_km2(c["worship"]),
        "c7": pct(c["tour"], pcount),
        # photo share is unstable below 5 heritage sites: leave it empty then
        "c8": None if photo[k][1] < 5 else round(100.0 * photo[k][0] / photo[k][1], 2),
        "s1": per_km2(c["edu"]),
        "s2": per_km2(c["health"]),
        "s3": fnum(ac.get("any_pct_400")),
        "s4": fnum(wk.get("walkability_index")),
        "s5": fnum(gp.get("service_per_km2")),
        "s6": per_km2(c["pubfin"]),
        "d1": fnum(gp.get("gap_score")),
        "d2": fnum(gp.get("service_per_km2")),
        "d3": fnum(wk.get("walkability_index")),
        "d4": fnum(nt.get("dead_end_length_pct")),
    }
    for i in ("c9", "c10", "c11", "c12", "s7", "s8", "s9", "s10", "s11", "s12",
              "d5", "d6", "d7", "d8", "d9", "d10", "d11", "d12"):
        v[i] = None

    # ---- data added from the GIS repository (population, fabric, libraries)
    pr_pop = pop.get(nm, {})
    population = fnum(pr_pop.get("POPULATION", ""))
    if not population:
        population = None

    def per_10k(x):
        return None if (not population or x is None) else round(10000.0 * x / population, 2)

    if population:
        v["c10"] = per_10k(c["book"] + c["library"] + gnum(nm, "library__count"))
        v["s7"] = per_10k(c["social"])
        v["s8"] = round(population / a, 1) if a else None
    worker = fnum(pr_pop.get("POP_WORKER", ""))
    nowork = fnum(pr_pop.get("POP_NOWORK", ""))
    if worker is not None and nowork is not None and (worker + nowork) > 0:
        v["d5"] = round(100.0 * nowork / (worker + nowork), 2)
    over6 = fnum(pr_pop.get("POP_OVER6", ""))
    litr = fnum(pr_pop.get("POP_LITRAC", ""))
    if over6 and litr is not None:
        v["d6"] = round(100.0 * max(0.0, (over6 - litr) / over6), 2)
    far = gnum(nm, "farsude__area_m2")
    if far is not None and a:
        v["d10"] = round(100.0 * min(far, a * 1e6) / (a * 1e6), 2)
    vals[k] = v

# ---------------------------------------------------------------- scores
meta = {d[0]: d for d in DEFS}
scores = {}

# z per indicator
Z = {}
for iid in meta:
    order = [k["name"] for k in official]
    zz = zrobust([vals[k].get(iid) for k in order])
    Z[iid] = {k: zz[j] for j, k in enumerate(order)}

for k in official:
    kv = k["name"]
    row = {}
    for dim in DIMS:
        num = den = 0.0
        for iid, d in meta.items():
            if d[1] != dim:
                continue
            x = vals[kv].get(iid)
            if x is None:
                continue
            sign = 1.0 if d[6] == "+" else -1.0
            num += d[7] * sign * Z[iid][kv]
            den += d[7]
        row[dim] = round(num / den, 3) if den else None
        row[dim + "_cov"] = round(den, 2)
    scores[kv] = row

def rescale(key):
    xs = [scores[k["name"]][key] for k in official if scores[k["name"]][key] is not None]
    if not xs:
        return {}
    lo, hi = min(xs), max(xs)
    if hi == lo:
        return {k["name"]: 50.0 for k in official if scores[k["name"]][key] is not None}
    return {k["name"]: round(100.0 * (scores[k["name"]][key] - lo) / (hi - lo), 1)
            for k in official if scores[k["name"]][key] is not None}

sc = {dim: rescale(dim) for dim in DIMS}

def rank(key, reverse=False):
    """Rank inside the area_basis group only: polygon areas and anchor circles
    are not comparable, so mixing them in one rank would mislead."""
    out = {}
    for grp in ("polygon_exact", "anchor_approx"):
        got = sorted([(k["name"], sc[key][k["name"]]) for k in official
                      if k["name"] in sc[key] and basis[k["name"]] == grp],
                     key=lambda t: t[1], reverse=not reverse)
        out.update({name: i + 1 for i, (name, _) in enumerate(got)})
    return out

rk = {"cultural": rank("cultural"), "social": rank("social"), "deprivation": rank("deprivation", True)}

# ---------------------------------------------------------------- write
with open(os.path.join(OUT, "region12_indicator_definitions.csv"), "w",
          newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["id", "dimension", "indicator", "definition", "source",
                "current_column_or_needed_dataset", "direction", "weight",
                "available_now", "mahalle_coverage"])
    POLY_ONLY = {"s3", "s4", "s5", "d1", "d2", "d3", "d4", "c10", "s7", "s8",
                 "d5", "d6"}
    for d in DEFS:
        cov = "20/20" if d[8] == "yes" and d[0] not in POLY_ONLY else (
            "13/20" if d[8] == "yes" else "0/20")
        w.writerow([d[0], d[1], d[2], d[3], d[4], d[5], d[6], f"{d[7]:.2f}",
                    "yes" if d[8] == "yes" else "no", cov])

ids = [d[0] for d in DEFS]
with open(os.path.join(OUT, "region12_indicator_matrix.csv"), "w",
          newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["mahalle", "name_en", "area_km2", "area_basis", "pois"] + ids)
    for n in official:
        k = n["name"]
        row = [k, n["name_en"], area[k] if area[k] is not None else "",
               basis[k], cnt[k]["pois"]]
        for iid in ids:
            x = vals[k].get(iid)
            row.append("" if x is None else f"{x:g}")
        w.writerow(row)

with open(os.path.join(OUT, "region12_indices_summary.csv"), "w",
          newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["mahalle", "name_en", "cultural_score_0_100", "cultural_weight_covered",
                "cultural_rank_in_group", "social_score_0_100", "social_weight_covered",
                "social_rank_in_group", "deprivation_score_0_100",
                "deprivation_weight_covered", "deprivation_rank_in_group", "area_basis",
                "group_n"])
    for n in official:
        k = n["name"]
        r = scores[k]
        w.writerow([k, n["name_en"],
                    sc["cultural"].get(k, ""), r["cultural_cov"],
                    rk["cultural"].get(k, ""),
                    sc["social"].get(k, ""), r["social_cov"], rk["social"].get(k, ""),
                    sc["deprivation"].get(k, ""), r["deprivation_cov"],
                    rk["deprivation"].get(k, ""), basis[k],
                    sum(1 for x in official if basis[x["name"]] == basis[k])])

with open(os.path.join(OUT, "region12_indicator_matrix.md"), "w", encoding="utf-8") as f:
    f.write("# Indicator matrix: social status, cultural status, deprivation\n\n")
    f.write("Region 12, Tehran. All 20 official mahalles.\n")
    f.write("Built from the files in `out/`; no Google Maps data.\n\n")
    f.write("## How to read this matrix\n\n")
    f.write("- **Direction `+`**: a higher value means a better cultural or social status.\n")
    f.write("- **For deprivation, `+`**: a higher value means **more deprived**.\n")
    f.write("- Weights sum to 1.00 inside each dimension.\n")
    f.write("- A weight marked `needed` cannot be computed yet. The score re-weights\n")
    f.write("  the available indicators and reports the covered weight in `*_weight_covered`.\n")
    f.write("- `polygon_exact`: OSM boundary area. `anchor_approx`: 240-380 m circle\n")
    f.write("  around the anchor point, because these 7 historic mahalles have no polygon.\n")
    f.write("  Their counts are records assigned to the anchor, so their densities are an\n")
    f.write("  upper bound. **Rank them only inside their own group.**\n\n")
    for dim, title in (("cultural", "Cultural status"), ("social", "Social status"),
                       ("deprivation", "Deprivation")):
        f.write("## %s indicators\n\n" % title)
        f.write("| ID | Indicator | Source | Current column / needed dataset | Dir. | Weight |\n")
        f.write("|---|---|---|---|---|---|\n")
        for d in DEFS:
            if d[1] != dim:
                continue
            f.write("| %s | %s | %s | `%s` | %s | %.2f |\n" %
                    (d[0], d[2], d[4], d[5], d[6], d[7]))
        f.write("\n")
    f.write("## Formula\n\n")
    f.write("`z = (x - median) / (1.4826 * MAD)`, clipped to [-3, 3].\n\n")
    f.write("`score = sum(weight * direction * z) / sum(weight of available indicators)`\n\n")
    f.write("Then min-max to 0-100 for reading only. The z-score keeps the sign.\n\n")
    f.write("## Current scores (computed from existing data)\n\n")
    f.write("| Mahalle | Cultural | Cov. | Rank* | Social | Cov. | Rank* | Deprivation | Cov. | Rank* | Area |\n")
    f.write("|---|---|---|---|---|---|---|---|---|---|---|\n")
    for n in official:
        k = n["name"]
        r = scores[k]
        f.write("| %s | %s | %.2f | %s | %s | %.2f | %s | %s | %.2f | %s | %s |\n" %
                (k, sc["cultural"].get(k, "-"), r["cultural_cov"], rk["cultural"].get(k, "-"),
                 sc["social"].get(k, "-"), r["social_cov"], rk["social"].get(k, "-"),
                 sc["deprivation"].get(k, "-"), r["deprivation_cov"],
                 rk["deprivation"].get(k, "-"), basis[k]))
    f.write("\n\\* Rank is inside the area_basis group only (13 polygon, 7 anchor).\n")
    f.write("A dash means the data cannot support that score yet.\n\n")
    f.write("Raw values for all 36 indicators are in `region12_indicator_matrix.csv`.\n")
    f.write("\n## Limits\n\n")
    f.write("1. Deprivation is now 47% covered for the 13 polygon mahalles and 10% for\n")
    f.write("   the 7 anchor mahalles (old fabric). Unemployment and literacy are now\n")
    f.write("   available; housing, education, car ownership and age structure remain\n")
    f.write("   missing (53% / 90%).\n")
    f.write("2. The 7 anchor mahalles have no polygon and no population. Their scores\n")
    f.write("   are partial and not comparable with the 13 polygon mahalles.\n")
    f.write("3. OSM counts measure mapped services, not service quality or use.\n")
    f.write("   They are a proxy, not a direct measure of social or cultural status.\n")
    f.write("4. Weights are expert judgement. Test them with PCA or a Delphi panel\n")
    f.write("   before using the scores for budget decisions.\n")
    f.write("5. `c8` is left empty below 5 heritage sites, where the share is unstable.\n")

weights = {d: round(sum(x[7] for x in DEFS if x[1] == d), 2) for d in DIMS}
print("indicators:", len(DEFS), "weights:", weights)
print("areas:", {k["name"]: (area[k["name"]], basis[k["name"]]) for k in official if basis[k["name"]] == "anchor_approx"})
print("cultural coverage:", sorted({scores[k["name"]]["cultural_cov"] for k in official}))
print("social coverage:", sorted({scores[k["name"]]["social_cov"] for k in official}))
print("deprivation coverage:", sorted({scores[k["name"]]["deprivation_cov"] for k in official}))
print("top cultural:", sorted(sc["cultural"].items(), key=lambda t: -t[1])[:3])
print("top social:", sorted(sc["social"].items(), key=lambda t: -t[1])[:3])
print("most deprived:", sorted(sc["deprivation"].items(), key=lambda t: -t[1])[:3])
print("wrote 3 csv files")
