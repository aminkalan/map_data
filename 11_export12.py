"""Export District 12: Excel workbook, interactive map, Persian HTML/MD report."""
import csv
import json
import os
from collections import Counter, defaultdict
from datetime import date

from shapely import wkt
from shapely.geometry import Point, mapping, shape as _shape
from shapely.prepared import prep
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import wikidata12

SRC = "data/d12"
OUT = "out"
rows = list(csv.DictReader(open(f"{OUT}/region12_pois.csv", encoding="utf-8-sig")))

# ------------------------------------------------------- Overture divisions (microhood/macrohood)
_over_div_path = f"{SRC}/extra/overture_divisions.geojson"
over_polys = []
if os.path.exists(_over_div_path):
    _gj = json.load(open(_over_div_path, encoding="utf-8"))
    for _f in _gj.get("features", []):
        try:
            _g = _shape(_f["geometry"])
        except Exception:
            continue
        if _g is None or _g.is_empty:
            continue
        _p = _f.get("properties", {}) or {}
        over_polys.append({
            "name": _p.get("name") or "",
            "name_en": _p.get("name_en"),
            "subtype": _p.get("subtype") or "",
            "area_km2": _p.get("area_km2"),
            "share": _p.get("share_in_district"),
            "geom": _g,
        })
over_polys_sorted = sorted(over_polys, key=lambda x: (x["area_km2"] if isinstance(x["area_km2"], (int, float)) else 1e9))


def over_hood(lon, lat):
    try:
        pt = Point(float(lon), float(lat))
    except (TypeError, ValueError):
        return ""
    for p in over_polys_sorted:
        if p["geom"].contains(pt):
            return p["name"]
    return ""


for _r in rows:
    try:
        _r["overture_hood"] = over_hood(float(_r["lon"]), float(_r["lat"]))
    except (TypeError, ValueError, KeyError):
        _r["overture_hood"] = ""

# ------------------------------------------- Wikidata: heritage, article, image
WIKI_SRC = f"{SRC}/extra/wikidata_landmarks.jsonl"
wm = wikidata12.load(WIKI_SRC) if os.path.exists(WIKI_SRC) else []
if wm:
    for r_ in rows:  # rebuild the columns on every run
        for c_ in wikidata12.FIELDS:
            r_[c_] = ""
    wikidata12.enrich(rows, wm)
    for r_ in rows:
        for c_ in wikidata12.FIELDS:
            r_.setdefault(c_, "")
    with open(f"{OUT}/region12_pois.csv", "w", newline="", encoding="utf-8-sig") as f:
        w_ = csv.DictWriter(f, fieldnames=list(rows[0].keys()), extrasaction="ignore")
        w_.writeheader()
        w_.writerows(rows)
    print("wikidata joined to OSM rows:", sum(1 for m in wm if m["matched_row"] is not None),
          "of", len(wm))
streets = list(csv.DictReader(open(f"{OUT}/region12_streets.csv", encoding="utf-8-sig")))
buildings = list(csv.DictReader(open(f"{OUT}/region12_buildings.csv", encoding="utf-8-sig")))
addresses = list(csv.DictReader(open(f"{OUT}/region12_addresses.csv", encoding="utf-8-sig")))
stats = json.load(open(f"{OUT}/stats12.json"))
neigh = json.load(open(f"{SRC}/neighborhoods.json"))
boundary = json.load(open(f"{SRC}/boundary.geojson"))

GROUPS = list(stats["groups"])
OSTAS = stats["official_neighborhoods"]
NCATS = [(n["name"], n["top_cats"]) for n in OSTAS]

# ------------------------------------------------------- per-neighbourhood profile
wm_nb = defaultdict(lambda: {"items": 0, "heritage": 0, "wiki": 0, "image": 0, "linked": 0})
for m_ in wm:
    d_ = wm_nb[m_.get("official") or "نامشخص"]
    d_["items"] += 1
    d_["heritage"] += 1 if m_.get("heritage") else 0
    d_["wiki"] += 1 if m_.get("wikipedia") else 0
    d_["image"] += 1 if m_.get("image") else 0
    d_["linked"] += 1 if m_.get("matched_row") is not None else 0

q_nb = defaultdict(Counter)
for r_ in rows:
    k_ = r_["neighborhood_official"]
    q_nb[k_]["phone"] += 1 if (r_["phone"] or r_["mobile"] or r_["contact:phone"]) else 0
    q_nb[k_]["web"] += 1 if (r_["website"] or r_["contact:website"]) else 0
    q_nb[k_]["hours"] += 1 if r_["opening_hours"] else 0

PROFILE_COLS = ["محله", "محدوده", "مساحت (km²)", "رکورد", "دارای نام",
                "تراکم (رکورد/km²)", "خیابان", "طول معابر (km)", "ثبت ملی",
                "اثر ویکی‌داده", "مقاله ویکی‌پدیا", "تصویر", "متصل به رکورد OSM",
                "دارای تلفن", "سهم تلفن", "سهم وبگاه", "سهم ساعت کاری",
                "پرتکرارترین انواع"]
prof = []
for o in OSTAS:
    w_ = wm_nb.get(o["name"], {})
    q_ = q_nb.get(o["name"], Counter())
    prof.append({
        "محله": o["name"],
        "محدوده": o["kind"],
        "مساحت (km²)": o["area_km2"] or "",
        "رکورد": o["pois"], "دارای نام": o["named"],
        "تراکم (رکورد/km²)": o["density"] or "",
        "خیابان": o["streets"], "طول معابر (km)": o["street_km"],
        "ثبت ملی": w_.get("heritage", 0), "اثر ویکی‌داده": w_.get("items", 0),
        "مقاله ویکی‌پدیا": w_.get("wiki", 0), "تصویر": w_.get("image", 0),
        "متصل به رکورد OSM": w_.get("linked", 0),
        "دارای تلفن": q_["phone"],
        "سهم تلفن": round(q_["phone"] / o["pois"] * 100, 1) if o["pois"] else "",
        "سهم وبگاه": round(q_["web"] / o["pois"] * 100, 1) if o["pois"] else "",
        "سهم ساعت کاری": round(q_["hours"] / o["pois"] * 100, 1) if o["pois"] else "",
        "پرتکرارترین انواع": "، ".join(c for c, _ in o["top_cats"][:3]),
    })
with open(f"{OUT}/region12_neighborhood_profile.csv", "w", newline="",
          encoding="utf-8-sig") as f:
    w_ = csv.DictWriter(f, fieldnames=PROFILE_COLS)
    w_.writeheader()
    w_.writerows(prof)
print("profile rows:", len(prof))

HDR = {
    "name": "نام", "name_en": "نام لاتین", "group": "گروه", "category": "نوع",
    "category_raw": "کد نوع", "neighborhood": "محدوده OSM",
    "neighborhood_official": "محله رسمی", "zone": "ناحیه",
    "lat": "عرض جغرافیایی", "lon": "طول جغرافیایی", "has_name": "دارای نام",
    "addr:street": "خیابان", "addr:housenumber": "پلاک", "addr:postcode": "کد پستی",
    "phone": "تلفن", "mobile": "موبایل", "contact:phone": "تلفن تماس",
    "website": "وبگاه", "contact:website": "وبگاه تماس", "email": "ایمیل",
    "contact:email": "ایمیل تماس", "opening_hours": "ساعت کاری", "operator": "بهره‌بردار",
    "brand": "برند", "cuisine": "نوع آشپزی", "capacity": "ظرفیت",
    "wheelchair": "دسترسی ویلچر", "religion": "دین", "denomination": "شاخه",
    "healthcare:speciality": "تخصص", "beds": "تعداد تخت", "description": "توضیح",
    "wikipedia": "ویکی‌پدیا", "wikidata": "ویکی‌داده", "internet_access": "اینترنت",
    "heritage": "ثبت ملی", "wiki_article": "مقاله ویکی‌پدیا", "wiki_image": "تصویر ویکی‌انبار",
    "outdoor_seating": "فضای باز", "takeaway": "بیرون‌بر", "delivery": "ارسال",
    "level": "طبقه", "building:levels": "تعداد طبقه", "area_m2": "مساحت (مترمربع)",
    "osm_id": "شناسه OSM", "other_tags": "سایر برچسب‌ها", "type": "نوع معبر",
    "overture_hood": "محدوده Overture",
    "highway": "کد معبر", "length_m": "طول (متر)", "lanes": "تعداد خط",
    "surface": "روسازی", "oneway": "یک‌طرفه", "maxspeed": "سرعت مجاز", "bridge": "پل",
    "tunnel": "تونل", "building": "نوع ساختمان",
}
COLS = ["name", "name_en", "group", "category", "category_raw", "neighborhood",
        "neighborhood_official", "overture_hood", "zone",
        "lat", "lon", "addr:street", "addr:housenumber", "addr:postcode", "phone",
        "mobile", "website", "email", "opening_hours", "operator", "brand", "cuisine",
        "wheelchair", "area_m2", "description", "wikipedia", "wikidata",
        "heritage", "wiki_article", "wiki_image", "osm_id", "other_tags"]
SCOLS = ["name", "name_en", "type", "highway", "neighborhood", "neighborhood_official",
         "zone", "length_m",
         "lanes", "surface", "oneway", "maxspeed", "bridge", "tunnel", "lat", "lon", "osm_id"]
BCOLS = ["name", "building", "building:levels", "neighborhood", "neighborhood_official",
         "zone", "addr:street",
         "addr:housenumber", "addr:postcode", "amenity", "shop", "area_m2", "lat", "lon", "osm_id"]
ACOLS = ["addr:street", "addr:housenumber", "addr:postcode", "neighborhood",
         "neighborhood_official", "zone",
         "lat", "lon", "osm_id"]

HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
HEAD_FONT = Font(color="FFFFFF", bold=True, size=11)
SUB_FILL = PatternFill("solid", fgColor="DCE6F1")

# ---------------------------------------------------------------- Excel
wb = Workbook()
wb.remove(wb.active)


def sheet(title, cols, data, widths=None):
    ws = wb.create_sheet(title[:31])
    ws.sheet_view.rightToLeft = True
    ws.freeze_panes = "A2"
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row=1, column=i, value=HDR.get(c, c))
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(
            c, 28 if c in ("name", "other_tags", "description") else 15)
    for ri, rec in enumerate(data, 2):
        for ci, c in enumerate(cols, 1):
            v = rec.get(c, "")
            if c in ("lat", "lon", "area_m2", "length_m") and v not in ("", None):
                try:
                    v = float(v)
                except ValueError:
                    pass
            ws.cell(row=ri, column=ci, value=v)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(data) + 1}"
    return ws


ws = wb.create_sheet("خلاصه")
ws.sheet_view.rightToLeft = True
for col, w in (("A", 44), ("B", 20), ("C", 20), ("D", 20), ("E", 20)):
    ws.column_dimensions[col].width = w
ws["A1"] = "داده‌های منطقه ۱۲ شهرداری تهران"
ws["A1"].font = Font(bold=True, size=16, color="1F4E78")
ws.merge_cells("A1:E1")
meta = [
    ("مساحت محدوده (کیلومترمربع)", stats["district_area_km2"]),
    ("مرز رسمی", "OSM relation/6729112 (admin_level 9)"),
    ("تاریخ استخراج", stats["generated"]),
    ("منبع داده", stats["source"]),
    ("تعداد محله دارای محدوده", len(stats["neighborhoods"])),
    ("تعداد محله رسمی", stats["official"]),
    ("تعداد ناحیه شهرداری", len(stats["zones"])),
    ("تعداد کل رکوردها", stats["total"]),
    ("رکوردهای دارای نام", stats["named"]),
    ("قطعه خیابان", stats["streets"]),
    ("نام خیابان یکتا", stats["street_names"]),
    ("طول کل معابر (کیلومتر)", stats["street_km"]),
    ("ساختمان ثبت‌شده", stats["buildings"]),
    ("ساختمان دارای پلاک", stats["buildings_with_addr"]),
    ("نقطه آدرس مستقل", stats["addresses"]),
    ("رکورد دارای تلفن", stats["with_phone"]),
    ("رکورد دارای وبگاه", stats["with_web"]),
    ("رکورد دارای ساعت کاری", stats["with_hours"]),
    ("رکورد دارای آدرس", stats["with_addr"]),
    ("رکورد دارای کد پستی", stats["with_postcode"]),
]
ws.cell(row=3, column=1, value="مشخصات کلی").font = Font(bold=True, size=12)
for i, (k, v) in enumerate(meta, 4):
    ws.cell(row=i, column=1, value=k).font = Font(bold=True)
    ws.cell(row=i, column=2, value=v)

r = 4 + len(meta) + 2
ws.cell(row=r, column=1, value="تعداد رکورد به تفکیک گروه").font = Font(bold=True, size=12)
for j, h in enumerate(("گروه", "تعداد", "سهم از کل"), 1):
    c = ws.cell(row=r + 1, column=j, value=h)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
for i, (g, n) in enumerate(stats["groups"].items(), r + 2):
    ws.cell(row=i, column=1, value=g)
    ws.cell(row=i, column=2, value=n)
    ws.cell(row=i, column=3, value=round(n / stats["total"] * 100, 1))

r2 = r + len(stats["groups"]) + 4
ws.cell(row=r2, column=1, value="جدول محله‌ها").font = Font(bold=True, size=12)
for j, h in enumerate(("محله", "مساحت (km²)", "رکورد", "تراکم (رکورد/km²)", "خیابان", "طول معابر (km)"), 1):
    c = ws.cell(row=r2 + 1, column=j, value=h)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
for i, n in enumerate(stats["neighborhoods"], r2 + 2):
    ws.cell(row=i, column=1, value=n["name"])
    ws.cell(row=i, column=2, value=n["area_km2"])
    ws.cell(row=i, column=3, value=n["pois"])
    ws.cell(row=i, column=4, value=n["density"])
    ws.cell(row=i, column=5, value=n["streets"])
    ws.cell(row=i, column=6, value=n["street_km"])

r3 = r2 + len(stats["neighborhoods"]) + 4
ws.cell(row=r3, column=1, value="نواحی شهرداری").font = Font(bold=True, size=12)
for j, h in enumerate(("ناحیه", "مساحت (km²)", "رکورد", "خیابان", "طول معابر (km)"), 1):
    c = ws.cell(row=r3 + 1, column=j, value=h)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
for i, z in enumerate(stats["zones"], r3 + 2):
    ws.cell(row=i, column=1, value=z["name"])
    ws.cell(row=i, column=2, value=z["area_km2"])
    ws.cell(row=i, column=3, value=z["pois"])
    ws.cell(row=i, column=4, value=z["streets"])
    ws.cell(row=i, column=5, value=z["street_km"])

by_group = defaultdict(list)
for r_ in rows:
    by_group[r_["group"]].append(r_)
for g in GROUPS:
    sheet(g, COLS, by_group.get(g, []))
sheet("همه رکوردها", COLS, rows)
sheet("خیابان‌ها", SCOLS, streets)
sheet("ساختمان‌ها", BCOLS, buildings)
sheet("آدرس‌ها", ACOLS, addresses)
sheet("پروفایل محله‌ها", PROFILE_COLS, prof,
      widths={"محله": 26, "پرتکرارترین انواع": 40})

# ------------------------------- indicator indices + 36-indicator matrix (18_indicator_matrix_12.py)
IDX_SUM = f"{OUT}/region12_indices_summary.csv"
IDX_MAT = f"{OUT}/region12_indicator_matrix.csv"
idx_summary, idx_matrix, MAT_IDS = [], [], []
if os.path.exists(IDX_SUM) and os.path.exists(IDX_MAT):
    idx_summary = list(csv.DictReader(open(IDX_SUM, encoding="utf-8-sig")))
    idx_matrix = list(csv.DictReader(open(IDX_MAT, encoding="utf-8-sig")))
    MAT_IDS = [c for c in idx_matrix[0].keys()
               if c not in ("mahalle", "name_en", "area_km2", "area_basis", "pois")]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return ""


if idx_summary:
    idx_cols = ["محله", "نام لاتین", "امتیاز فرهنگی", "پوشش وزن فرهنگی", "رتبه فرهنگی",
                "امتیاز اجتماعی", "پوشش وزن اجتماعی", "رتبه اجتماعی",
                "امتیاز محرومیت", "پوشش وزن محرومیت", "رتبه محرومیت",
                "مبنای محدوده", "تعداد محله در گروه"]
    def rank(v):
        return int(float(v)) if v not in ("", None) else ""

    idx_data = [{"محله": s["mahalle"], "نام لاتین": s["name_en"],
                 "امتیاز فرهنگی": num(s["cultural_score_0_100"]),
                 "پوشش وزن فرهنگی": num(s["cultural_weight_covered"]),
                 "رتبه فرهنگی": rank(s["cultural_rank_in_group"]),
                 "امتیاز اجتماعی": num(s["social_score_0_100"]),
                 "پوشش وزن اجتماعی": num(s["social_weight_covered"]),
                 "رتبه اجتماعی": rank(s["social_rank_in_group"]),
                 "امتیاز محرومیت": num(s["deprivation_score_0_100"]),
                 "پوشش وزن محرومیت": num(s["deprivation_weight_covered"]),
                 "رتبه محرومیت": rank(s["deprivation_rank_in_group"]),
                 "مبنای محدوده": s["area_basis"],
                 "تعداد محله در گروه": rank(s["group_n"])} for s in idx_summary]
    sheet("شاخص‌های محله", idx_cols, idx_data,
          widths={"محله": 26, "نام لاتین": 26, "مبنای محدوده": 18})
    mat_cols = ["محله", "نام لاتین", "مساحت (km²)", "مبنای محدوده", "رکورد"] + MAT_IDS
    mat_data = [{"محله": m["mahalle"], "نام لاتین": m["name_en"],
                 "مساحت (km²)": num(m["area_km2"]), "مبنای محدوده": m["area_basis"],
                 "رکورد": m["pois"],
                 **{i: num(m[i]) for i in MAT_IDS}} for m in idx_matrix]
    sheet("ماتریس ۳۶ شاخص", mat_cols, mat_data, widths={"محله": 26, "نام لاتین": 26})
    print("indicator sheets:", len(idx_summary), "x", len(MAT_IDS))

# ------------------------------- GIS repository: population, land use, layers (19_gis_repo_12.py)
def _load(name):
    p = os.path.join(OUT, name)
    return list(csv.DictReader(open(p, encoding="utf-8-sig"))) if os.path.exists(p) else []

# population sheet
pop_rows = _load("region12_population_mahalle.csv")
if pop_rows:
    pop_cols = ["محله", "مساحت (km²)", "نواحی سرشماری", "جمعیت (سرشماری)",
                "خانوار", "مرد", "زن", "باسواد", "شاغل", "بیکار", "واحد مسکونی",
                "۶ سال به بالا", "۱۰ سال به بالا", "زیر ۵ سال",
                "جمعیت (data.tehran.ir)", "منبع"]
    pop_data = [{"محله": r["mahalle"], "مساحت (km²)": num(r["area_km2"]),
                 " zones سرشماری": num(r["census_zones"]),
                 "جمعیت (سرشماری)": num(r["POPULATION"]),
                 "خانوار": num(r["NO_FAMILY"]), "مرد": num(r["POP_MEN"]),
                 "زن": num(r["POP_WOMEN"]), "باسواد": num(r["POP_LITRAC"]),
                 "شاغل": num(r["POP_WORKER"]), "بیکار": num(r["POP_NOWORK"]),
                 "واحد مسکونی": num(r["SUM_VAHED"]),
                 "۶ سال به بالا": num(r["POP_OVER6"]),
                 "۱۰ سال به بالا": num(r["POP_OVER10"]),
                 "زیر ۵ سال": num(r["POP_UNDER5"]),
                 "جمعیت (data.tehran.ir)": r["population_api_data_tehran_ir"],
                 "منبع": r["source_note"]} for r in pop_rows]
    sheet("جمعیت محله", pop_cols, pop_data, widths={"محله": 26, "منبع": 52})

# land use sheet
lu_rows = _load("region12_landuse_mahalle.csv")
if lu_rows:
    lu_codes = [c for c in lu_rows[0].keys() if c.startswith("code")]
    lu_cols = ["محله", "مساحت (km²)", "پوشش کاربری (m²)"] + lu_codes
    lu_data = [{"محله": r["mahalle"], "مساحت (km²)": num(r["area_km2"]),
                "پوشش کاربری (m²)": num(r["land_use_total_m2"])}
               for r in lu_rows]
    for d, r in zip(lu_data, lu_rows):
        for c in lu_codes:
            d[c] = num(r[c])
    sheet("کاربری زمین", lu_cols, lu_data, widths={"محله": 26})

# gis coverage sheet (selected metrics)
gis_rows = _load("region12_gis_repo_mahalle.csv")
if gis_rows:
    pick = ["farsude__area_m2", "green__area_m2", "metro_station__count",
            "metro_line__length_m", "tarikhi__length_m", "tehran_park__count",
            "tehran_park__area_m2", "education_center__count", "library__count",
            "medical_center__count", "worship_area__count", "cemetery__count",
            "shrine__count", "monument__count", "sport_area__count",
            "stadium__count", "commercial_area__count", "factory__count",
            "industrial_complex__count", "police_station__count",
            "pool__count", "parking__count", "museum__count", "hotel__count",
            "service_area__count", "all_roads__length_m", "major_roads__length_m",
            "street__length_m", "canal__length_m", "qanat__length_m",
            "embankment__length_m", "river_line__length_m", "bridge__length_m",
            "fence__length_m"]
    present = [k for k in pick if k in gis_rows[0]]
    gis_cols = ["محله", "مساحت (km²)"] + present
    gis_data = [{"محله": r["mahalle"], "مساحت (km²)": num(r["area_km2"])}
                for r in gis_rows]
    for d, r in zip(gis_data, gis_rows):
        for k in present:
            d[k] = num(r[k])
    sheet("پوشش GIS محله", gis_cols, gis_data, widths={"محله": 26})

# inventory sheet
inv_rows = _load("region12_gis_repo_inventory.csv")
if inv_rows:
    inv_cols = ["لایه", "فایل", "رکورد", "در منطقه ۱۲", "نوع", "وضعیت"]
    inv_data = [{"لایه": r["لایه"], "فایل": r["فایل"], "رکورد": num(r["رکورد"]),
                 "در منطقه ۱۲": num(r["در منطقه ۱۲"]), "نوع": r["نوع"],
                 "وضعیت": r["وضعیت"]} for r in inv_rows]
    sheet("لایههای GIS", inv_cols, inv_data, widths={"لایه": 22, "فایل": 40, "وضعیت": 28})

WCOLS = ["نام", "نوع", "ثبت ملی", "مقاله ویکی‌پدیا", "تصویر", "محله رسمی",
         "محدوده OSM", "عرض جغرافیایی", "طول جغرافیایی", "شناسه ویکی‌داده", "وضعیت"]
wdata = [{"نام": m_["name"], "نوع": m_.get("types", ""), "ثبت ملی": m_.get("heritage", ""),
          "مقاله ویکی‌پدیا": m_.get("wikipedia", ""), "تصویر": m_.get("image", ""),
          "محله رسمی": m_.get("official", ""), "محدوده OSM": m_.get("neighborhood", ""),
          "عرض جغرافیایی": m_["lat"], "طول جغرافیایی": m_["lon"],
          "شناسه ویکی‌داده": m_["qid"],
          "وضعیت": "متصل به رکورد OSM" if m_.get("matched_row") is not None else "اثر مستقل"}
         for m_ in wm]
sheet("ویکی‌داده", WCOLS, wdata,
      widths={"نام": 36, "مقاله ویکی‌پدیا": 42, "تصویر": 42})

ncols = ["name", "area_km2", "pois", "named", "density", "streets", "street_km"]
wsn = wb.create_sheet("جدول محله‌ها")
wsn.sheet_view.rightToLeft = True
wsn.freeze_panes = "A2"
heads = ["محله", "مساحت (km²)", "رکورد", "دارای نام", "تراکم", "خیابان", "طول معابر (km)"] + GROUPS
for i, h in enumerate(heads, 1):
    c = wsn.cell(row=1, column=i, value=h)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
    wsn.column_dimensions[get_column_letter(i)].width = 20 if i > 1 else 24
for ri, n in enumerate(stats["neighborhoods"], 2):
    vals = [n["name"], n["area_km2"], n["pois"], n["named"], n["density"],
            n["streets"], n["street_km"]] + [n["groups"].get(g, 0) for g in GROUPS]
    for ci, v in enumerate(vals, 1):
        wsn.cell(row=ri, column=ci, value=v)
wsn.auto_filter.ref = f"A1:{get_column_letter(len(heads))}{len(stats['neighborhoods']) + 1}"

wso = wb.create_sheet("جدول محله‌های رسمی")
wso.sheet_view.rightToLeft = True
wso.freeze_panes = "A2"
oheads = ["محله رسمی", "نوع", "محدوده OSM", "مساحت (km²)", "رکورد", "دارای نام",
          "تراکم", "خیابان", "طول معابر (km)"] + GROUPS
for i, h in enumerate(oheads, 1):
    c = wso.cell(row=1, column=i, value=h)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
    wso.column_dimensions[get_column_letter(i)].width = 20 if i > 1 else 24
for ri, o in enumerate(OSTAS, 2):
    vals = [o["name"], o["kind"], o["parent"] or o["name"],
            o["area_km2"] if o["area_km2"] else "—", o["pois"], o["named"],
            o["density"] if o["area_km2"] else "—", o["streets"], o["street_km"]] + \
        [o["groups"].get(g, 0) for g in GROUPS]
    for ci, v in enumerate(vals, 1):
        wso.cell(row=ri, column=ci, value=v)
wso.auto_filter.ref = f"A1:{get_column_letter(len(oheads))}{len(OSTAS) + 1}"

# sheet: Overture divisions (microhood/macrohood)
wsd = wb.create_sheet("محدوده‌های Overture")
wsd.sheet_view.rightToLeft = True
wsd.freeze_panes = "A2"
dheads = ["نام", "نام لاتین", "نوع", "مساحت (km²)", "سهم در منطقه"]
for i, h in enumerate(dheads, 1):
    c = wsd.cell(row=1, column=i, value=h)
    c.fill = HEAD_FILL
    c.font = HEAD_FONT
    wsd.column_dimensions[get_column_letter(i)].width = 26 if i <= 2 else 16
for ri, p in enumerate(sorted(over_polys, key=lambda x: (x["subtype"], x["name"])), 2):
    vals = [p["name"], p.get("name_en") or "", p["subtype"],
            p.get("area_km2") if p.get("area_km2") is not None else "",
            p.get("share") if p.get("share") is not None else ""]
    for ci, v in enumerate(vals, 1):
        wsd.cell(row=ri, column=ci, value=v)
wsd.auto_filter.ref = f"A1:E{len(over_polys) + 1}"

wb.save(f"{OUT}/region12_data.xlsx")
print("xlsx:", len(wb.sheetnames), "sheets")

# ---------------------------------------------------------------- map
zone_geom = [{"name": z["name"], "prep": prep(wkt.loads(z["wkt"]))}
             for z in json.load(open(f"{SRC}/zones.json"))]


def zone_of(lon, lat):
    p = Point(lon, lat)
    for z in zone_geom:
        if z["prep"].contains(p):
            return z["name"]
    return ""


# OSM records: source "OpenStreetMap" (last two fields: source, extra note)
pts = [[float(r["lat"]), float(r["lon"]), r["name"] or "(بدون نام)", r["category"],
        r["group"], r["neighborhood_official"], r["zone"],
        r["phone"] or r["mobile"] or r["contact:phone"],
        r["website"] or r["contact:website"], r["opening_hours"],
        (r["addr:street"] + (" پلاک " + r["addr:housenumber"] if r["addr:housenumber"] else ""))
        if r["addr:street"] else "", r["osm_id"], r["neighborhood"],
        "OpenStreetMap", "", r.get("heritage", ""), r.get("wiki_article", ""),
        r.get("wiki_image", ""), r.get("overture_hood", "")] for r in rows]

# Overture places: separate group "Overture", own colour, own source label
extra_rows = []
EXTRA_PLACES = f"{SRC}/extra/overture_places.jsonl"
if os.path.exists(EXTRA_PLACES):
    for line in open(EXTRA_PLACES, encoding="utf-8"):
        if line.strip():
            extra_rows.append(json.loads(line))
ours = [[p["lat"], p["lon"], p["name"] or "(بدون نام)",
         (p["category"] or "این دسته بدون نام").replace("_", " "), "Overture",
         p["official"], zone_of(p["lon"], p["lat"]), "", "", "", "",
         p["id"], p["neighborhood"], "Overture Maps",
         {"name": "هم‌نام با رکورد OSM در ۸۰ متر",
          "near": "نزدیک رکورد OSM با نام دیگر"}.get(p["duplicate"], ""),
         over_hood(p["lon"], p["lat"])]
        for p in extra_rows]
pts += ours

# Wikidata landmarks without an OSM twin: own layer, own colour
free_wm = [m for m in wm if m.get("matched_row") is None]
wm_pts = [[m["lat"], m["lon"], m["name"], m.get("types") or "", "ویکی‌داده",
           m.get("official") or "", zone_of(m["lon"], m["lat"]), "", "", "", "",
           m["qid"], m.get("neighborhood") or "", "Wikidata",
           "اثر ثبت‌شده در ویکی‌داده" if m.get("heritage") else "",
           m.get("heritage") or "", m.get("wikipedia") or "", m.get("image") or "",
           over_hood(m["lon"], m["lat"])]
          for m in free_wm]
pts += wm_pts
colors = ["#e6194b", "#3cb44b", "#f5a623", "#4363d8", "#f58231", "#911eb4", "#46a5f0",
          "#f032e6", "#8bc34a", "#fabebe", "#008080", "#c9a227", "#9a6324", "#800000",
          "#808000", "#aaffc3", "#000075", "#808080", "#e6beff", "#ffd8b1"]
cmap = {g: colors[i % len(colors)] for i, g in enumerate(GROUPS)}
cmap["Overture"] = "#111111"  # separate colour for the non-OSM source
cmap["ویکی‌داده"] = "#6a1b9a"  # third source: Wikidata landmarks
ndata = [{"name": n["name"], "name_en": n["name_en"], "area": n["area_km2"],
          "pois": next(s["pois"] for s in stats["neighborhoods"] if s["name"] == n["name"]),
          "geojson": mapping(wkt.loads(n["wkt"]))} for n in neigh]

# Overture polygons (filtered to district 12) for the map layer
_district_geom = _shape(boundary["geometry"])
over_geojson = []
for p in over_polys:
    if p["geom"].is_empty:
        continue
    try:
        if not _district_geom.intersects(p["geom"]):
            continue
        if not _district_geom.contains(p["geom"].centroid):
            # keep if mostly inside (share >= 0.5)
            if not (isinstance(p["share"], (int, float)) and p["share"] >= 0.5):
                continue
    except Exception:
        continue
    over_geojson.append({
        "name": p["name"], "name_en": p["name_en"], "subtype": p["subtype"],
        "area_km2": p["area_km2"], "share": p["share"],
        "geojson": mapping(p["geom"].intersection(_district_geom)),
    })

# ---------------------------------------------------------------- heat layer (200 m grid)
heat_geojson = []
heat_stats = {}
_heat_gj_path = f"{OUT}/region12_heat.geojson"
_heat_stats_path = f"{OUT}/heat_stats.json"
if os.path.exists(_heat_gj_path):
    try:
        _hg = json.load(open(_heat_gj_path, encoding="utf-8"))
        heat_geojson = _hg.get("features", [])
    except Exception:
        heat_geojson = []
if os.path.exists(_heat_stats_path):
    try:
        heat_stats = json.load(open(_heat_stats_path, encoding="utf-8"))
    except Exception:
        heat_stats = {}

# ---------------------------------------------------------------- gap stats (cold cells)
gap_stats = {}
_gap_stats_path = f"{OUT}/gap_stats.json"
if os.path.exists(_gap_stats_path):
    try:
        gap_stats = json.load(open(_gap_stats_path, encoding="utf-8"))
    except Exception:
        gap_stats = {}

# ---------------------------------------------------------------- walk layer (pedestrian lines)
walk_geojson = []
_walk_gj_path = f"{OUT}/region12_walk.geojson"
if os.path.exists(_walk_gj_path):
    try:
        _wg = json.load(open(_walk_gj_path, encoding="utf-8"))
        walk_geojson = _wg.get("features", [])
    except Exception:
        walk_geojson = []

# ---------------------------------------------------------------- walkability layer
walkability_geojson = []
walkability_stats = {}
_wk_csv_path = f"{OUT}/region12_walkability.csv"
_wk_stats_path = f"{OUT}/walkability_stats.json"
if os.path.exists(_wk_stats_path):
    try:
        walkability_stats = json.load(open(_wk_stats_path, encoding="utf-8"))
    except Exception:
        walkability_stats = {}
_nb_geom = {n["name"]: mapping(wkt.loads(n["wkt"])) for n in neigh}
if os.path.exists(_wk_csv_path):
    _wk_rows = list(csv.DictReader(open(_wk_csv_path, encoding="utf-8-sig")))
    _wk = []
    for _r in _wk_rows:
        if _r["neighbourhood"] not in _nb_geom:
            continue
        try:
            _v = float(_r["walkability_index"])
        except (TypeError, ValueError):
            continue
        _wk.append((_v, _r))
    _WKC = ["#edf8e9", "#c7e9c0", "#a1d99b", "#74c476", "#31a354", "#006d2c"]
    for _v, _r in _wk:
        _ci = min(len(_WKC) - 1, max(0, int(_v * len(_WKC))))
        walkability_geojson.append({
            "type": "Feature",
            "geometry": _nb_geom[_r["neighbourhood"]],
            "properties": {
                "neighbourhood": _r["neighbourhood"],
                "walkability_index": _v,
                "walk_km_per_km2": float(_r["walk_km_per_km2"]),
                "intersections_per_km2": float(_r["intersections_per_km2"]),
                "service_proximity_pct_400": float(_r["service_proximity_pct_400"]),
                "color": _WKC[_ci],
            },
        })

# ---------------------------------------------------------------- walk centrality layer
centrality_geojson = []
_cent_path = f"{OUT}/region12_walk_centrality.geojson"
if os.path.exists(_cent_path):
    try:
        _cg = json.load(open(_cent_path, encoding="utf-8"))
        _cf = _cg.get("features", [])
    except Exception:
        _cf = []
    if _cf:
        _vals = sorted(f["properties"]["betweenness"] for f in _cf)
        _qs = [_vals[min(len(_vals) - 1, int(q * len(_vals)))] for q in (0.5, 0.75, 0.9, 0.97, 0.995)]
        _CRC = ["#fee5d9", "#fcbba1", "#fc9272", "#fb6a4a", "#de2d26", "#a50f15"]
        centrality_geojson = []
        for _f in _cf:
            _v = _f["properties"]["betweenness"]
            _ci = sum(1 for _b in _qs if _v > _b)
            _f["properties"]["color"] = _CRC[_ci]
            centrality_geojson.append(_f)

# ---------------------------------------------------------------- network quality layer
network_quality_geojson = []
_netq_path = f"{OUT}/region12_network_quality.csv"
if os.path.exists(_netq_path):
    _nq_rows = list(csv.DictReader(open(_netq_path, encoding="utf-8-sig")))
    _nq_vals = sorted(float(r["dead_end_length_pct"]) for r in _nq_rows)
    _nq_qs = [_nq_vals[min(len(_nq_vals) - 1, int(q * len(_nq_vals)))] for q in (0.2, 0.4, 0.6, 0.8)]
    _NQC = ["#fee6ce", "#fdd0a2", "#fdae6b", "#e6550d", "#a63603"]
    for _r in _nq_rows:
        if _r["neighbourhood"] not in _nb_geom:
            continue
        _v = float(_r["dead_end_length_pct"])
        _ci = sum(1 for _b in _nq_qs if _v > _b)
        network_quality_geojson.append({
            "type": "Feature",
            "geometry": _nb_geom[_r["neighbourhood"]],
            "properties": {
                "neighbourhood": _r["neighbourhood"],
                "dead_end_length_pct": _v,
                "dead_end_per_km2": float(_r["dead_end_per_km2"]),
                "street_km": float(_r["street_km"]),
                "unnamed_edges_pct": float(_r["unnamed_edges_pct"]),
                "mean_degree": float(_r["mean_degree"]),
                "color": _NQC[_ci],
            },
        })

# ---------------------------------------------------------------- commercial corridors layer
corridors_geojson = []
_corr_path = f"{OUT}/region12_corridors.geojson"
if os.path.exists(_corr_path):
    try:
        corridors_geojson = json.load(open(_corr_path, encoding="utf-8")).get("features", [])
    except Exception:
        corridors_geojson = []

map_html = """<!DOCTYPE html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>نقشه داده‌های منطقه ۱۲ تهران</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css">
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css">
<style>
body{margin:0;font-family:Tahoma,sans-serif;background:#f5f6f8;font-size:13px}
#head{padding:10px 16px;background:#1f4e78;color:#fff;display:flex;flex-wrap:wrap;gap:12px;align-items:baseline}
#head b{font-size:17px}
#bar{padding:8px 12px;background:#fff;border-bottom:1px solid #ddd;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
#bar label{display:inline-flex;align-items:center;gap:4px;white-space:nowrap;cursor:pointer;margin-left:8px}
#bar select,#bar input{padding:5px 8px;border:1px solid #bbb;border-radius:4px;font-family:inherit}
#groups{max-height:66px;overflow:auto;width:100%}
#map{height:calc(100vh - 200px)}
.dot{display:inline-block;width:11px;height:11px;border-radius:50%}
.pop{font-size:12px;line-height:1.8;min-width:190px}
.pop b{font-size:13px;color:#1f4e78}
.pop .muted{color:#666}
.lbl{background:rgba(255,255,255,.85);border:0;font-size:11px;padding:0 3px;box-shadow:none}
</style></head><body>
<div id="head"><b>داده‌های منطقه ۱۲ شهرداری تهران</b>
<span>__N__ رکورد</span><span>__NO__ مکان Overture</span><span>__NOP__ محدوده Overture</span><span>__NW__ اثر ویکی‌داده</span><span>__NN__ محله</span>
<span>منبع: OpenStreetMap + Overture Maps + Wikidata</span></div>
<div id="bar">
<strong>محله:</strong><select id="nb"><option value="">همه محله‌ها</option>__NOPT__</select>
<strong>ناحیه:</strong><select id="zn"><option value="">همه نواحی</option>__ZOPT__</select>
<strong>جستجو:</strong><input id="q" placeholder="نام مکان..." size="18">
<span id="cnt" style="color:#1f4e78"></span>
<div id="groups"></div>
<label><input type="checkbox" id="ovtToggle" checked><span class="dot" style="background:#ff7f0e"></span>محدوده‌های Overture</label>
<label><input type="checkbox" id="heatToggle"><span class="dot" style="background:#cc4c02"></span>حرارت خدمات (۲۰۰ م)</label>
<label><input type="checkbox" id="coldToggle"><span class="dot" style="background:#1f78b4"></span>سلول‌های سرد (شکاف)</label>
<label><input type="checkbox" id="walkToggle"><span class="dot" style="background:#2ca02c"></span>پیاده‌روها</label>
<label><input type="checkbox" id="walkabilityToggle"><span class="dot" style="background:#31a354"></span>قابلیت پیاده‌روی</label>
<label><input type="checkbox" id="centToggle"><span class="dot" style="background:#a50f15"></span>گلوگاه‌های پیاده (مرکزیت)</label>
<label><input type="checkbox" id="netqToggle"><span class="dot" style="background:#e6550d"></span>کیفیت شبکه معابر (بن‌بست)</label>
<label><input type="checkbox" id="corrToggle"><span class="dot" style="background:#d94801"></span>کریدورهای تجاری</label>
</div>
<div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
<script>
var DATA=__DATA__, ND=__ND__, BD=__BD__, COL=__COL__, OVER=__OP__, HEAT=__HEAT__, HSTATS=__HSTATS__, GSTATS=__GSTATS__, WALK=__WALK__, WK=__WALKABILITY__, WKSTATS=__WKSTATS__, CENT=__CENT__, NETQ=__NETQ__, CORR=__CORR__;
var map=L.map('map').setView([35.6797,51.4295],14);
L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Tiles &copy; Esri'}).addTo(map);
var bd=L.geoJSON(BD,{style:{color:'#c0392b',weight:3,fill:false,dashArray:'6 4'}}).addTo(map);
var nlayer=L.geoJSON(null,{style:function(f){return {color:'#1f4e78',weight:1.4,fillColor:'#1f4e78',fillOpacity:.05,dashArray:'4 3'}},
  onEachFeature:function(f,l){var p=f.properties;
    l.bindTooltip(p.name+' — '+p.pois+' رکورد',{permanent:false,className:'lbl',direction:'center'});
    l.bindPopup('<div class="pop"><b>محله '+p.name+'</b><br>مساحت: '+p.area+' کیلومترمربع<br>رکورد: '+p.pois+'</div>');}}).addTo(map);
ND.forEach(function(n){ nlayer.addData({type:'Feature',properties:{name:n.name,area:n.area,pois:n.pois},
  geometry:n.geojson}); });
var ovLayer=L.geoJSON(null,{style:function(f){return {color:'#ff7f0e',weight:1.2,fillColor:'#ff7f0e',fillOpacity:.06,dashArray:'4 3'}},
  onEachFeature:function(f,l){l.bindTooltip((f.properties.name||'')+' — '+(f.properties.subtype||''),{className:'lbl',direction:'center'});}}).addTo(map);
OVER.forEach(function(o){ if(o.geojson) ovLayer.addData({type:'Feature',properties:{name:o.name,subtype:o.subtype,area:o.area_km2},geometry:o.geojson}); });
document.getElementById('ovtToggle').onchange=function(e){ if(e.target.checked) map.addLayer(ovLayer); else map.removeLayer(ovLayer); };
// heat layer
var heatLayer=L.geoJSON(null,{style:function(f){
  var v=f.properties.per_km2||0, bins=(HSTATS.bins||[]), cols=(HSTATS.colors||[]);
  var ci=0; for(var i=0;i<bins.length;i++){ if(v<=bins[i]){ ci=i; break; } if(i===bins.length-1) ci=bins.length-1; }
  if(bins.length===0) ci=0;
  var c=cols[ci]||'#fee391';
  return {color:'#555',weight:.4,fillColor:c,fillOpacity:.55};
}, onEachFeature:function(f,l){
  var p=f.properties;
  l.bindTooltip((p.neighbourhood||'')+' — '+p.service_pois+' خدمت، '+p.per_km2+'/km²',{className:'lbl',direction:'center'});
  l.bindPopup('<div class="pop"><b>سلول '+p.cell+'</b><br>محله: '+p.neighbourhood+'<br>خدمات: '+p.service_pois+'<br>کل POI: '+p.all_pois+'<br>در km²: '+p.per_km2+'<br>گروه برتر: '+p.top_group+'</div>');
}});
if(HEAT && HEAT.length){ HEAT.forEach(function(f){ heatLayer.addData(f); }); }
var heatToggle=document.getElementById('heatToggle');
if(heatToggle){ heatToggle.onchange=function(e){ if(e.target.checked) map.addLayer(heatLayer); else map.removeLayer(heatLayer); }; }
// cold cells layer (gap)
var coldLayer=L.geoJSON(null,{style:function(f){ return {color:'#1f78b4',weight:1.2,fillColor:'#1f78b4',fillOpacity:.35}; },
  onEachFeature:function(f,l){ var p=f.properties;
    l.bindTooltip((p.neighbourhood||'')+' — '+p.service_pois+' خدمت، '+p.per_km2+'/km²',{className:'lbl',direction:'center'});
    l.bindPopup('<div class="pop"><b>سلول سرد '+p.cell+'</b><br>محله: '+p.neighbourhood+'<br>خدمات: '+p.service_pois+'<br>در km²: '+p.per_km2+'</div>');}});
if(HEAT && HEAT.length && GSTATS && GSTATS.q25_cell_per_km2!=null){
  var q25=GSTATS.q25_cell_per_km2;
  HEAT.forEach(function(f){ if((f.properties.per_km2||0)<=q25) coldLayer.addData(f); });
}
var coldToggle=document.getElementById('coldToggle');
if(coldToggle){ coldToggle.onchange=function(e){ if(e.target.checked) map.addLayer(coldLayer); else map.removeLayer(coldLayer); }; }
// walk layer (pedestrian lines)
var walkLayer=L.geoJSON(null,{style:function(f){return {color:'#2ca02c',weight:2,opacity:.75};},
  onEachFeature:function(f,l){var p=f.properties;
    l.bindTooltip((p.name||'')+' — '+(p.highway||'')+' — '+(p.length_m||0)+' م',{className:'lbl',direction:'center'});
    l.bindPopup('<div class="pop"><b>'+(p.name||'(بدون نام)')+'</b><br>نوع: '+(p.highway||'')+'<br>طول: '+(p.length_m||0)+' م<br>محله: '+(p.neighbourhood||'—')+'</div>');}});
if(WALK && WALK.length){ WALK.forEach(function(f){ walkLayer.addData(f); }); }
var walkToggle=document.getElementById('walkToggle');
if(walkToggle){ walkToggle.onchange=function(e){ if(e.target.checked) map.addLayer(walkLayer); else map.removeLayer(walkLayer); }; }
// walkability layer (neighbourhood choropleth)
var wkLayer=L.geoJSON(null,{style:function(f){ var p=f.properties;
  return {color:'#2f6b3a',weight:1,fillColor:p.color||'#edf8e9',fillOpacity:.55};},
  onEachFeature:function(f,l){var p=f.properties;
    l.bindTooltip(p.neighbourhood+' — شاخص '+p.walkability_index,{className:'lbl',direction:'center'});
    l.bindPopup('<div class="pop"><b>'+p.neighbourhood+'</b><br>شاخص قابلیت پیاده‌روی: <b>'+p.walkability_index+'</b><br>پیاده‌رو: '+p.walk_km_per_km2+' km/km²<br>تقاطع: '+p.intersections_per_km2+'/km²<br>نزدیکی خدمات (۴۰۰ م): '+p.service_proximity_pct_400+'٪</div>');}});
if(WK && WK.length){ WK.forEach(function(f){ wkLayer.addData(f); }); }
var walkabilityToggle=document.getElementById('walkabilityToggle');
if(walkabilityToggle){ walkabilityToggle.onchange=function(e){ if(e.target.checked) map.addLayer(wkLayer); else map.removeLayer(wkLayer); }; }
// walk centrality layer (bottleneck segments)
var centLayer=L.geoJSON(null,{style:function(f){ var p=f.properties;
  return {color:p.color||'#a50f15',weight:1.5+4*(p.betweenness||0)/0.05,opacity:.9};},
  onEachFeature:function(f,l){var p=f.properties;
    l.bindTooltip((p.name||'(بدون نام)')+' — '+p.betweenness,{className:'lbl',direction:'center'});
    l.bindPopup('<div class="pop"><b>'+(p.name||'(بدون نام)')+'</b><br>مرکزیت (betweenness): '+p.betweenness+'<br>نوع: '+p.highway+'<br>طول: '+p.length_m+' م<br>محله: '+(p.neighbourhood||'—')+'</div>');}});
if(CENT && CENT.length){ CENT.forEach(function(f){ centLayer.addData(f); }); }
var centToggle=document.getElementById('centToggle');
if(centToggle){ centToggle.onchange=function(e){ if(e.target.checked) map.addLayer(centLayer); else map.removeLayer(centLayer); }; }
// network quality layer (neighbourhood choropleth, dead-end share)
var netqLayer=L.geoJSON(null,{style:function(f){ var p=f.properties;
  return {color:'#7f2704',weight:1,fillColor:p.color||'#fee6ce',fillOpacity:.55};},
  onEachFeature:function(f,l){var p=f.properties;
    l.bindTooltip(p.neighbourhood+' — بن‌بست '+p.dead_end_length_pct+'٪ طول',{className:'lbl',direction:'center'});
    l.bindPopup('<div class="pop"><b>'+p.neighbourhood+'</b><br>سهم طول بن‌بست: '+p.dead_end_length_pct+'٪<br>بن‌بست در km²: '+p.dead_end_per_km2+'<br>طول معابر: '+p.street_km+' km<br>معابر بی‌نام: '+p.unnamed_edges_pct+'٪<br>میانگین درجه: '+p.mean_degree+'</div>');}});
if(NETQ && NETQ.length){ NETQ.forEach(function(f){ netqLayer.addData(f); }); }
var netqToggle=document.getElementById('netqToggle');
if(netqToggle){ netqToggle.onchange=function(e){ if(e.target.checked) map.addLayer(netqLayer); else map.removeLayer(netqLayer); }; }
// commercial corridors layer
var corrLayer=L.geoJSON(null,{style:function(f){ var s=f.properties.services||0;
  return {color:'#d94801',weight:1.5+4.5*Math.min(1,s/180),opacity:.9};},
  onEachFeature:function(f,l){var p=f.properties;
    l.bindTooltip(p.name+' — '+p.services+' خدمت',{className:'lbl',direction:'center'});
    l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>خدمات: '+p.services+'<br>طول: '+p.length_m+' م<br>خدمت در ۱۰۰ متر: '+p.services_per_100m+'<br>نوع: '+p.highway+'<br>محله: '+(p.neighbourhood||'—')+'</div>');}});
if(CORR && CORR.length){ CORR.forEach(function(f){ corrLayer.addData(f); }); }
var corrToggle=document.getElementById('corrToggle');
if(corrToggle){ corrToggle.onchange=function(e){ if(e.target.checked) map.addLayer(corrLayer); else map.removeLayer(corrLayer); }; }
map.fitBounds(bd.getBounds());
var cluster=L.markerClusterGroup({chunkedLoading:true,maxClusterRadius:46,disableClusteringAtZoom:18});
map.addLayer(cluster);
var markers=[], active={}, nb='', zn='', q='';
var gbox=document.getElementById('groups');
Object.keys(COL).forEach(function(g){
  active[g]=true;
  var l=document.createElement('label');
  l.innerHTML='<input type="checkbox" checked data-g="'+g+'"><span class="dot" style="background:'+COL[g]+'"></span>'+g;
  l.querySelector('input').onchange=function(e){active[g]=e.target.checked;draw();};
  gbox.appendChild(l);
});
DATA.forEach(function(d,i){
  var ov=(d[4]==='Overture');
  var m=L.circleMarker([d[0],d[1]], ov
    ? {radius:5,color:COL[d[4]],weight:2,fillColor:'#ffffff',fillOpacity:.9,dashArray:'2 2'}
    : (d[4]==='ویکی‌داده'
      ? {radius:5,color:COL[d[4]],weight:2,fillColor:'#f3e5f5',fillOpacity:.95}
      : {radius:4,color:COL[d[4]],weight:1,fillColor:COL[d[4]],fillOpacity:.85}));
  m._g=d[4]; m._nb=d[5]; m._zn=d[6]; m._s=(d[2]+' '+(d[3]||'')).toLowerCase();
  var h='<div class="pop"><b>'+(d[2]||'(بدون نام)')+'</b><br>'+(d[3]||'')+' — '+d[4];
  h+='<br>منبع: <b>'+d[13]+'</b>';
  if(d[14]) h+=' <span class="muted">('+d[14]+')</span>';
  h+='<br><span class="muted">محله: '+(d[5]||'—')+' | ناحیه: '+(d[6]||'—')+' | محدوده OSM: '+(d[12]||'—')+'</span>';
  if(d[18]) h+='<br><span class="muted">محدوده Overture: '+d[18]+'</span>';
  if(d[7]) h+='<br>تلفن: <span dir="ltr">'+d[7]+'</span>';
  if(d[8]) h+='<br>وبگاه: <span dir="ltr">'+d[8]+'</span>';
  if(d[9]) h+='<br>ساعت کاری: '+d[9];
  if(d[10]) h+='<br>آدرس: '+d[10];
  if(d[15]) h+='<br>ثبت ملی: <b>'+d[15]+'</b>';
  if(d[16]) h+='<br><a href="'+d[16]+'" target="_blank">مقاله ویکی‌پدیا</a>';
  if(d[17]) h+='<br><a href="'+d[17]+'" target="_blank">تصویر</a>';
  h+='<br><span class="muted">شناسه: '+d[11]+'</span></div>';
  m.bindPopup(h);
  markers.push(m);
});

var nsel=document.getElementById('nb'), zsel=document.getElementById('zn'), qi=document.getElementById('q'),
    cnt=document.getElementById('cnt');
nsel.onchange=function(){nb=this.value;draw();};
zsel.onchange=function(){zn=this.value;draw();};
var t=null; qi.oninput=function(){clearTimeout(t); var v=this.value.trim().toLowerCase();
  t=setTimeout(function(){q=v;draw();},220);};
function draw(){
  cluster.clearLayers(); var n=0;
  for(var i=0;i<markers.length;i++){
    var m=markers[i];
    if(!active[m._g]) continue;
    if(nb && m._nb!==nb) continue;
    if(zn && m._zn!==zn) continue;
    if(q && m._s.indexOf(q)<0) continue;
    cluster.addLayer(m); n++;
  }
  cnt.textContent=n.toLocaleString('fa')+' رکورد نمایش داده شد';
}
draw();
</script></body></html>"""

nopt = "".join(f'<option value="{o["name"]}">{o["name"]}</option>' for o in OSTAS)
zopt = "".join(f'<option value="{z["name"]}">{z["name"]}</option>' for z in stats["zones"])
map_html = (map_html.replace("__DATA__", json.dumps(pts, ensure_ascii=False))
            .replace("__COL__", json.dumps(cmap, ensure_ascii=False))
            .replace("__BD__", json.dumps(boundary, ensure_ascii=False))
            .replace("__ND__", json.dumps(ndata, ensure_ascii=False))
            .replace("__OP__", json.dumps(over_geojson, ensure_ascii=False))
            .replace("__HEAT__", json.dumps(heat_geojson, ensure_ascii=False))
            .replace("__HSTATS__", json.dumps(heat_stats, ensure_ascii=False))
            .replace("__GSTATS__", json.dumps(gap_stats, ensure_ascii=False))
            .replace("__WALK__", json.dumps(walk_geojson, ensure_ascii=False))
            .replace("__WALKABILITY__", json.dumps(walkability_geojson, ensure_ascii=False))
            .replace("__WKSTATS__", json.dumps(walkability_stats, ensure_ascii=False))
            .replace("__CENT__", json.dumps(centrality_geojson, ensure_ascii=False))
            .replace("__NETQ__", json.dumps(network_quality_geojson, ensure_ascii=False))
            .replace("__CORR__", json.dumps(corridors_geojson, ensure_ascii=False))
            .replace("__NOPT__", nopt).replace("__ZOPT__", zopt)
            .replace("__N__", format(len(rows), ","))
            .replace("__NO__", format(len(ours), ","))
            .replace("__NOP__", format(len(over_geojson), ","))
            .replace("__NW__", format(len(wm), ","))
            .replace("__NN__", str(len(OSTAS))))
open(f"{OUT}/region12_map.html", "w", encoding="utf-8").write(map_html)
print("map written:", len(rows), "OSM +", len(ours), "Overture points")

# ---------------------------------------------------------------- report
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def bar(n, mx):
    return (f'<div style="background:#1f4e78;height:12px;width:{max(2, round(n / mx * 100))}%;'
            f'border-radius:3px"></div>')


gmax = max(stats["groups"].values())
grows = "".join(
    f"<tr><td>{esc(g)}</td><td>{n:,}</td><td>{n / stats['total'] * 100:.1f}٪</td>"
    f"<td style='width:38%'>{bar(n, gmax)}</td></tr>" for g, n in stats["groups"].items())
cmax = stats["cats"][0]["n"]
crows = "".join(
    f"<tr><td>{esc(c['group'])}</td><td>{esc(c['cat'])}</td><td>{c['n']:,}</td>"
    f"<td style='width:28%'>{bar(c['n'], cmax)}</td></tr>" for c in stats["cats"][:40])
smax = stats["top_streets"][0][1]
srows = "".join(
    f"<tr><td>{i}</td><td>{esc(n)}</td><td>{l / 1000:.2f}</td>"
    f"<td style='width:30%'>{bar(l, smax)}</td></tr>"
    for i, (n, l) in enumerate(stats["top_streets"], 1))

def fmt(x, nd=2):
    if not isinstance(x, (int, float)):
        return "—"
    return f"{x:,.{nd}f}" if nd else f"{x:,.0f}"


orows = "".join(
    f"<tr><td><b>{esc(o['name'])}</b></td><td>{esc(o['kind'])}</td>"
    f"<td>{esc(o['parent'] or o['name'])}</td><td>{fmt(o['area_km2'])}</td>"
    f"<td>{o['pois']:,}</td><td>{o['named']:,}</td>"
    f"<td>{fmt(o['density'], 0) if o['area_km2'] else '—'}</td><td>{o['streets']:,}</td>"
    f"<td>{o['street_km']:.1f}</td><td>{esc('، '.join(c for c, _ in o['top_cats'][:3]))}</td></tr>"
    for o in OSTAS)
mrows = "".join(
    f"<tr><td>{esc(o['name'])}</td><td>{esc(o['parent'] or o['name'])}</td>"
    f"<td><span dir='ltr'>{o['anchor'][1]:.5f}, {o['anchor'][0]:.5f}</span></td>"
    f"<td>{o['radius_m']}</td><td>{esc(o['source'])}</td></tr>"
    for o in OSTAS if o["anchor"])

prof_rows = "".join(
    f"<tr><td><b>{esc(p['محله'])}</b></td><td>{esc(p['محدوده'])}</td>"
    f"<td>{fmt(p['مساحت (km²)'])}</td><td>{p['رکورد']:,}</td>"
    f"<td>{fmt(p['تراکم (رکورد/km²)'], 0)}</td><td>{p['ثبت ملی']:,}</td>"
    f"<td>{p['اثر ویکی‌داده']:,}</td><td>{p['مقاله ویکی‌پدیا']:,}</td>"
    f"<td>{p['تصویر']:,}</td><td>{p['متصل به رکورد OSM']:,}</td>"
    f"<td>{str(p['سهم تلفن']) + '٪' if p['سهم تلفن'] != '' else '—'}</td>"
    f"<td>{esc(p['پرتکرارترین انواع'])}</td></tr>" for p in prof)

zrows = "".join(
    f"<tr><td>{esc(z['name'])}</td><td>{z['area_km2']:.2f}</td><td>{z['pois']:,}</td>"
    f"<td>{z['streets']:,}</td><td>{z['street_km']:.1f}</td>"
    f"<td>{esc('، '.join(c for c, _ in z['top_cats']))}</td></tr>"
    for z in stats["zones"])

over_counts = Counter(p["subtype"] for p in over_polys)
over_rows = "".join(f"<tr><td>{esc(k or '—')}</td><td>{v}</td></tr>" for k, v in over_counts.items())

# per-neighbourhood detail
cats_by_nb = defaultdict(Counter)
streets_by_nb = defaultdict(lambda: defaultdict(int))
for r_ in rows:
    cats_by_nb[r_["neighborhood_official"]][r_["category"] or "—"] += 1
for s in streets:
    streets_by_nb[s["neighborhood_official"]][s["name"]] += int(float(s["length_m"] or 0))

detail = []
for n in OSTAS:
    cats = cats_by_nb[n["name"]].most_common(10)
    ssl = sorted(streets_by_nb[n["name"]].items(), key=lambda x: -x[1])[:5]
    cat_html = "".join(f"<tr><td>{esc(c)}</td><td>{k:,}</td></tr>" for c, k in cats)
    st_html = "".join(f"<tr><td>{esc(s)}</td><td>{l / 1000:.2f}</td></tr>" for s, l in ssl)
    detail.append(f"""
<details><summary><b>{esc(n['name'])}</b> — {n['pois']:,} رکورد{('، ' + format(n['area_km2'], '.2f') + ' کیلومترمربع') if n['area_km2'] else ' (بدون محدوده)'}</summary>
<div class="two">
<table><tr><th>نوع</th><th>تعداد</th></tr>{cat_html}</table>
<table><tr><th>خیابان</th><th>طول (km)</th></tr>{st_html}</table>
</div></details>""")

places_rows = "".join(
    f"<tr><td>{esc(p['name'])}</td><td>{esc(p.get('name_en', ''))}</td><td>{esc(p['place'])}</td>"
    f"<td><span dir='ltr'>{p['lat']:.5f}, {p['lon']:.5f}</span></td></tr>"
    for p in stats["place_nodes"] if p["place"] == "neighbourhood")

# ------------------------------------------- indicator section for the report
def _sc(v, nd=1):
    try:
        return f"{float(v):,.{nd}f}"
    except (TypeError, ValueError):
        return "—"


idx_section = ""
if idx_summary:
    def _asp(v):
        return "چندضلعی رسمی" if v == "polygon_exact" else (
            "دایره شاخص (تقریبی)" if v == "anchor_approx" else str(v))

    _r = "".join(
        f"<tr><td><b>{esc(s['mahalle'])}</b></td>"
        f"<td>{_sc(s['cultural_score_0_100'])}</td><td class='small'>{_sc(s['cultural_weight_covered'], 2)}</td>"
        f"<td>{s['cultural_rank_in_group'] or '—'}</td>"
        f"<td>{_sc(s['social_score_0_100'])}</td><td class='small'>{_sc(s['social_weight_covered'], 2)}</td>"
        f"<td>{s['social_rank_in_group'] or '—'}</td>"
        f"<td>{_sc(s['deprivation_score_0_100'])}</td><td class='small'>{_sc(s['deprivation_weight_covered'], 2)}</td>"
        f"<td>{s['deprivation_rank_in_group'] or '—'}</td>"
        f"<td>{_asp(s['area_basis'])}</td></tr>" for s in idx_summary)
    idx_section = f"""
<h2>۳٫۲. شاخص‌های وضعیت اجتماعی، فرهنگی و محرومیت</h2>
<p>این شاخص‌ها از ۳۶ نماگر ساخته شده‌اند: ۱۲ نماگر فرهنگی، ۱۲ نماگر اجتماعی و ۱۲ نماگر محرومیت.
هر نماگر یک وزن دارد و وزن‌های هر بُعد جمعاً ۱٫۰۰ است.
امتیاز هر محله از میانگین وزنی z مقاوم (میانه و MAD، بریده در بازه ±۳) می‌آید و سپس برای خوانایی به بازه ۰ تا ۱۰۰ برده می‌شود.
ستون «پوشش وزن» کنار هر امتیاز می‌گوید چه سهمی از وزن آن بُعد واقعاً محاسبه شده است.
امتیاز با وزن‌های موجود باز نرمال می‌شود، پس امتیاز با پوشش ۰٫۳۷ را نباید با امتیاز پوشش ۰٫۷۵ هم‌تراز خواند.</p>
<div class="scrollx"><table><tr><th>محله</th><th>فرهنگی</th><th>پوشش وزن</th><th>رتبه</th>
<th>اجتماعی</th><th>پوشش وزن</th><th>رتبه</th>
<th>محرومیت</th><th>پوشش وزن</th><th>رتبه</th><th>مبنای محدوده</th></tr>{_r}</table></div>
<p class="small">فایل‌ها: <code>region12_indices_summary.csv</code> و <code>region12_indicator_matrix.csv</code>؛
برگه‌های «شاخص‌های محله» و «ماتریس ۳۶ شاخص» در اکسل. تعریف کامل ۳۶ نماگر، منبع، جهت و وزن در
<code>region12_indicator_definitions.csv</code> و <code>region12_indicator_matrix.md</code> است.</p>
<div class="note">
<p><b>سه محدودیت را در خواندن این جدول در نظر بگیرید.</b></p>
<p>۱) رتبه‌ها فقط داخل هر گروه معنا دارند. ۱۳ محله چندضلعی رسمی دارند و ۷ محله تاریخی (سعدی، ارگ، لاله‌زار، پانزده خرداد، مولوی، امین‌حضور، عودلاجان) فقط یک دایره حول نقطه شاخص دارند؛ تراکم آن‌ها سقف است، نه مقدار دقیق.</p>
<p>۲) پوشش داده یکسان نیست: فرهنگی ۰٫۷۰ تا ۰٫۷۵، اجتماعی ۰٫۷۰ برای ۱۳ محله و ۰٫۳۶ برای ۷ محله، محرومیت ۰٫۳۷ و فقط برای ۱۳ محله.</p>
<p>۳) شمارش‌های OSM «خدمات نقشه‌شده» را می‌سنجند، نه کیفیت یا میزان استفاده را. جمعیت، بیکاری و سواد از نواحی سرشماری مخزن GIS اضافه شدند (بخش ۳٫۳)؛ مسکن، آموزش، مالکیت خودرو و ساختار سنی هنوز نیست. بنابراین امتیاز محرومیت هنوز بیشتر شاخص دسترسی به خدمات است، نه سنجه مستقیم پایگاه اجتماعی.</p>
</div>
"""

# ---- 3.3 population + environment (from the GIS repository) ----
_pop_rows = _load("region12_population_mahalle.csv")
_gis_rows = _load("region12_gis_repo_mahalle.csv")
if _pop_rows and _gis_rows:
    _pm = {r["mahalle"]: r for r in _pop_rows}
    _gm = {r["mahalle"]: r for r in _gis_rows}
    _rows33 = []
    for r in _pop_rows:
        n = r["mahalle"]
        g = _gm.get(n, {})
        pop = num(r["POPULATION"])
        far = num(g.get("farsude__area_m2"))
        green = num(g.get("green__area_m2"))
        area = num(r["area_km2"])
        _rows33.append((n, pop, (pop / area if pop and area else None),
                        (100.0 * far / (area * 1e6) if far is not None and area else None),
                        (green / pop if green and pop else None)))
    _r33 = "".join(
        f"<tr><td>{n}</td><td>{'' if p is None else f'{p:,.0f}'}</td>"
        f"<td>{'' if d is None else f'{d:,.0f}'}</td>"
        f"<td>{'' if f is None else f'{f:.1f}'}</td>"
        f"<td>{'' if g is None else f'{g:.1f}'}</td></tr>"
        for n, p, d, f, g in _rows33)
    report_extra = f"""<h2>۳٫۳. جمعیت و کیفیت محیط (داده‌های مخزن GIS)</h2>
<p>جمعیت از نواحی سرشماری مخزن GIS (Population/population.shp) برای ۱۳ محله چندضلعی جمع‌شده است؛
۷ محله تاریخی دایره‌ای جمعیت جداگانه ندارند. بافت فرسوده از پلیگون‌های فرسوده مخزن GIS (منطقه ۱۲/Farsude.shp)
و فضای سبز از پلیگون‌های Green.shp استخراج شده است. برگه‌های «جمعیت محله»، «کاربری زمین» و
«پوشش GIS محله» در اکسل همین داده‌ها را به‌صورت کامل دارند.</p>
<div class="scrollx"><table><tr><th>محله</th><th>جمعیت (سرشماری)</th><th>تراکم (نفر/km²)</th><th>بافت فرسوده (%)</th><th>فضای سبز (m²/نفر)</th></tr>{_r33}</table></div>
"""

report = f"""<!DOCTYPE html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>گزارش داده‌های منطقه ۱۲ تهران</title>
<style>
body{{font-family:Tahoma,sans-serif;max-width:1080px;margin:0 auto;padding:24px;line-height:1.9;color:#222}}
h1{{color:#1f4e78;border-bottom:3px solid #1f4e78;padding-bottom:8px}}
h2{{color:#1f4e78;margin-top:34px}} h3{{color:#1f4e78}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin:12px 0}}
th{{background:#1f4e78;color:#fff;padding:7px;text-align:right;font-weight:600}}
td{{padding:6px 7px;border-bottom:1px solid #e3e3e3;vertical-align:top}}
tr:nth-child(even){{background:#f7f9fc}}
.kpi{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}}
.kpi div{{background:#eef3f9;border-right:4px solid #1f4e78;padding:10px 14px;border-radius:4px}}
.kpi b{{display:block;font-size:22px;color:#1f4e78}}
.note{{background:#fff8e1;border-right:4px solid #f0ad4e;padding:12px 16px;border-radius:4px;margin:14px 0}}
.ok{{background:#eef7ee;border-right:4px solid #2e7d32;padding:12px 16px;border-radius:4px}}
details{{background:#fafbfd;border:1px solid #e0e6ef;border-radius:5px;padding:8px 12px;margin:8px 0}}
summary{{cursor:pointer;color:#1f4e78;padding:4px 0}}
.two{{display:flex;gap:16px;flex-wrap:wrap}} .two table{{flex:1;min-width:280px}}
code{{background:#eef1f5;padding:1px 5px;border-radius:3px;direction:ltr;display:inline-block}}
.small{{font-size:12px;color:#555}}
.scrollx{{overflow-x:auto}}
</style></head><body>
<h1>داده‌های منطقه ۱۲ شهرداری تهران</h1>
<p>تاریخ تهیه: {stats['generated']} — منبع: OpenStreetMap (استخراج تهران، ۵ دسامبر ۲۰۲۶) — مجوز داده: ODbL</p>
<div class="kpi">
<div><b>{stats['total']:,}</b>رکورد کل</div>
<div><b>{stats['named']:,}</b>رکورد دارای نام</div>
<div><b>{len(stats['neighborhoods'])}</b>محله دارای محدوده</div>
<div><b>{stats['official']}</b>محله رسمی</div>
<div><b>{len(stats['zones'])}</b>ناحیه شهرداری</div>
<div><b>{len(stats['official_missing_polygon'])}</b>محله بدون محدوده</div>
<div><b>{stats['streets']:,}</b>قطعه خیابان</div>
<div><b>{stats['street_names']:,}</b>نام خیابان یکتا</div>
<div><b>{stats['street_km']:,.1f}</b>کیلومتر معبر</div>
<div><b>{len(wm):,}</b>اثر و نقطه ویکی‌داده</div>
<div><b>{sum(1 for m in wm if m.get('heritage')):,}</b>اثر ثبت ملی</div>
<div><b>{stats['district_area_km2']:.2f}</b>کیلومترمربع</div>
</div>

<div class="note">
<b>درباره منبع داده:</b> گوگل مپ استخراج انبوه داده را مجاز نمی‌داند و برای آن API عمومی رایگان ندارد.
این مجموعه از OpenStreetMap ساخته شده است؛ همان منبع آزادی که پروژه منطقه ۲۲ استفاده می‌کند.
همه رکوردها، معابر، ساختمان‌ها و آدرس‌های قابل استخراج از این محدوده در فایل‌های خروجی آمده‌اند.
برای افزودن امتیاز، تعداد نظر و دسته‌بندی گوگل باید از Google Places API (سرویس پرداختی) استفاده شود.
</div>

<h2>۱. روش کار</h2>
<p>مرز منطقه ۱۲ از رابطه اداری <span dir="ltr">relation/6729112</span> (سطح ۹) در OpenStreetMap گرفته شد.
محدوده ۱۳ محله از رابطه‌های سطح ۱۱ و ۶ ناحیه شهرداری از رابطه‌های سطح ۱۰ ساخته شد.
نام ۲۰ محله رسمی به هر رکورد نسبت داده شد: ۱۳ نام از چندضلعی OSM و ۷ نام تاریخی از نقطه شاخص.
سه گذر پردازشی روی استخراج تهران انجام شد: نخست رابطه‌ها، سپس هندسه مرزها، سپس همه گره‌ها، راه‌ها و رابطه‌های داخل چندضلعی منطقه.
هر عارضه به محله و ناحیه خود نسبت داده شد؛ در همپوشانی، محدوده کوچک‌تر ملاک است.
رکوردهای تکراری (همان نام و همان نوع در فاصله کمتر از ۶۰ متر) یک‌بار نگه داشته شدند.
مساحت محدوده {stats['district_area_km2']:.2f} کیلومترمربع و پوشش محدوده‌های محله ۱۰۰٪ است.</p>

<h2>۲. محله‌های رسمی</h2>
<p>۱۳ محله چندضلعی OSM دارند. ۷ محله تاریخی چندضلعی ندارند و با یک نقطه شاخص و شعاع پوشش تعریف شده‌اند.
هر رکورد یک نام رسمی دارد؛ در همپوشانی، نزدیک‌ترین نقطه شاخص ملاک است.</p>
<table><tr><th>محله</th><th>نوع</th><th>محدوده OSM</th><th>مساحت (km²)</th><th>رکورد</th><th>دارای نام</th>
<th>تراکم (رکورد/km²)</th><th>قطعه خیابان</th><th>طول معابر (km)</th><th>پرتکرارترین انواع</th></tr>{orows}</table>
<p class="small">جمع رکوردهای {stats['official']} محله رسمی {stats['official_total']:,} است و با کل رکوردها برابر است؛ هر رکورد به یک محله نسبت داده شده است.</p>
<details><summary><b>نقشه تناظر نام رسمی با محدوده OSM و نقطه شاخص</b></summary>
<table><tr><th>محله</th><th>محدوده OSM میزبان</th><th>نقطه شاخص</th><th>شعاع (متر)</th><th>شاهد مکانی</th></tr>{mrows}</table>
</details>

<h2>۳. نواحی شهرداری</h2>
<table><tr><th>ناحیه</th><th>مساحت (km²)</th><th>رکورد</th><th>قطعه خیابان</th><th>طول معابر (km)</th><th>پرتکرارترین انواع</th></tr>{zrows}</table>

<h3>محدوده‌های Overture (microhood/macrohood)</h3>
<p>پلیگون‌های Overture برای خوشه‌بندی زیرمحله‌ای و مرزهای غیررسمی به نقشه اضافه شدند (لایهٔ نارنجی). هر رکورد یک برچسب «محدوده Overture» از کوچک‌ترین پلیگون شامل آن نقطه گرفته است. برگه «محدوده‌های Overture» در اکسل فهرست کامل ۶۱ پلیگون را دارد.</p>
<table><tr><th>نوع</th><th>تعداد</th></tr>{over_rows}</table>

<h2>۳٫۱. پروفایل محله‌به‌محله</h2>
<p>این جدول برای هر یک از ۲۰ محله رسمی، حجم داده، کیفیت داده و شمار آثار ثبت‌شده را کنار هم می‌گذارد.
ستون‌های «ثبت ملی»، «مقاله» و «تصویر» از ویکی‌داده می‌آیند (CC0).
ستون «متصل به رکورد OSM» می‌گوید چند اثر ویکی‌داده به یک رکورد OSM وصل شده و اطلاعاتش را روی همان رکورد گذاشته است.
اثرهایی که رکورد OSM ندارند، لایه جداگانه «ویکی‌داده» روی نقشه دارند.</p>
<table><tr><th>محله</th><th>محدوده</th><th>مساحت (km²)</th><th>رکورد</th><th>تراکم</th>
<th>ثبت ملی</th><th>اثر ویکی‌داده</th><th>مقاله</th><th>تصویر</th><th>متصل به OSM</th>
<th>سهم تلفن</th><th>پرتکرارترین انواع</th></tr>{prof_rows}</table>
<p class="small">فایل این جدول: <code>region12_neighborhood_profile.csv</code> و برگه «پروفایل محله‌ها» در اکسل.</p>

{idx_section}
<h2>۴. توزیع گروه‌ها</h2>
<table><tr><th>گروه</th><th>تعداد</th><th>سهم</th><th></th></tr>{grows}</table>

<h2>۵. پرتکرارترین انواع</h2>
<table><tr><th>گروه</th><th>نوع</th><th>تعداد</th><th></th></tr>{crows}</table>

<h2>۶. خیابان‌های اصلی</h2>
<p>مجموع طول قطعات هر نام خیابان، مرتب‌شده نزولی.</p>
<table><tr><th>#</th><th>نام خیابان</th><th>طول (km)</th><th></th></tr>{srows}</table>

<h2>۷. جزئیات هر محله</h2>
<p>برای دیدن پرتکرارترین انواع و پنج خیابان اصلی هر محله، روی نام محله بزنید.</p>
{''.join(detail)}

<h2>۸. کیفیت داده</h2>
<table>
<tr><th>شاخص</th><th>تعداد</th><th>سهم از رکوردها</th></tr>
<tr><td>دارای شماره تلفن</td><td>{stats['with_phone']:,}</td><td>{stats['with_phone'] / stats['total'] * 100:.1f}٪</td></tr>
<tr><td>دارای وبگاه</td><td>{stats['with_web']:,}</td><td>{stats['with_web'] / stats['total'] * 100:.1f}٪</td></tr>
<tr><td>دارای ساعت کاری</td><td>{stats['with_hours']:,}</td><td>{stats['with_hours'] / stats['total'] * 100:.1f}٪</td></tr>
<tr><td>دارای خیابان در آدرس</td><td>{stats['with_addr']:,}</td><td>{stats['with_addr'] / stats['total'] * 100:.1f}٪</td></tr>
<tr><td>دارای کد پستی</td><td>{stats['with_postcode']:,}</td><td>{stats['with_postcode'] / stats['total'] * 100:.1f}٪</td></tr>
<tr><td>دارای شناسه ویکی‌داده یا ویکی‌پدیا</td><td>{stats['with_wiki']:,}</td><td>{stats['with_wiki'] / stats['total'] * 100:.1f}٪</td></tr>
<tr><td>ساختمان ثبت‌شده (با پلاک: {stats['buildings_with_addr']:,})</td><td>{stats['buildings']:,}</td><td>—</td></tr>
<tr><td>نقطه آدرس مستقل</td><td>{stats['addresses']:,}</td><td>—</td></tr>
</table>

<h2>۹. نقاط محله در OpenStreetMap</h2>
<p>این نقاط مرجع مکانی محله‌ها هستند. محدوده‌های چندضلعی بالا از رابطه‌های سطح ۱۱ ساخته شده‌اند.
برای ۷ محله تاریخی که چندضلعی ندارند، نقطه شاخص و شعاع پوشش مبنای برچسب‌گذاری است.</p>
<table><tr><th>نام</th><th>نام لاتین</th><th>نوع</th><th>مختصات</th></tr>{places_rows}</table>

<h2>۱۰. محدودیت‌ها</h2>
<div class="note">
<p><b>این داده از گوگل مپ نیست.</b> استخراج خودکار و انبوه از نقشه گوگل خلاف شرایط استفاده گوگل است.
داده گوگل فقط از راه Places API و با هزینه و کلید اختصاصی قابل دریافت است.</p>
<p>پوشش OpenStreetMap در تهران کامل نیست. در این محدوده {stats['with_phone']:,} رکورد تلفن،
{stats['with_web']:,} رکورد وبگاه و {stats['with_hours']:,} رکورد ساعت کاری دارند.
شمار ساختمان‌های ثبت‌شده ({stats['buildings']:,}) از واقعیت کمتر است، چون بخش بزرگی از ساختمان‌های تهران در OSM ترسیم نشده‌اند.
محله‌های قدیمی ارگ، عودلاجان، سعدی، لاله‌زار، مولوی، امین‌حضور و پانزده خرداد در OSM چندضلعی ندارند.
این ۷ محله با یک نقطه شاخص و شعاع پوشش به جدول اضافه شده‌اند. برچسب آن‌ها تقریبی است و بر پایه نزدیکی به نقطه شاخص است، نه مرز رسمی.
محدوده ۱۳ محله دیگر از رابطه‌های سطح ۱۱ آمده است. مراجع شهرداری برای این منطقه ۱۳ تا ۱۶ محله می‌گویند و فهرست‌ها یکسان نیستند.</p>
</div>

<h2>۱۱. فایل‌های خروجی</h2>
<table>
<tr><th>فایل</th><th>محتوا</th></tr>
<tr><td><code>region12_data.xlsx</code></td><td>کاربرگ اکسل: خلاصه، جدول محله‌ها، نواحی، هر گروه، همه رکوردها، خیابان‌ها، ساختمان‌ها، آدرس‌ها</td></tr>
<tr><td><code>region12_pois.csv</code></td><td>همه رکوردها با محله، ناحیه، تماس، آدرس و برچسب‌های کامل (UTF-8)</td></tr>
<tr><td><code>region12_streets.csv</code></td><td>قطعات خیابان با طول، خط عبور، روسازی، سرعت مجاز و محله</td></tr>
<tr><td><code>region12_neighborhoods.csv</code></td><td>جدول محله‌ها با مساحت، تراکم و تعداد هر گروه</td></tr>
<tr><td><code>region12_official_neighborhoods.csv</code></td><td>جدول ۲۰ محله رسمی با نوع، محدوده OSM، رکورد و خیابان</td></tr>
<tr><td><code>region12_neighborhood_profile.csv</code></td><td>پروفایل ۲۰ محله رسمی: حجم، کیفیت، ثبت ملی، مقاله و تصویر</td></tr>
<tr><td><code>region12_neighborhood_mapping.csv</code></td><td>نقشه تناظر نام رسمی با محدوده OSM، نقطه شاخص و شعاع پوشش</td></tr>
<tr><td><code>region12_buildings.csv</code></td><td>ساختمان‌ها با پلاک، تعداد طبقه و مساحت</td></tr>
<tr><td><code>region12_addresses.csv</code></td><td>نقاط آدرس بدون نام مکان</td></tr>
<tr><td><code>region12_pois.geojson</code></td><td>لایه مکانی نقاط و مرز منطقه برای GIS</td></tr>
<tr><td><code>region12_neighborhoods.geojson</code></td><td>چندضلعی محله‌ها با تعداد رکورد</td></tr>
<tr><td><code>region12_map.html</code></td><td>نقشه تعاملی با فیلتر گروه، محله، ناحیه و جستجوی نام</td></tr>
<tr><td><code>region12_indices_summary.csv</code></td><td>امتیاز فرهنگی، اجتماعی و محرومیت ۲۰ محله با پوشش وزن و رتبه</td></tr>
<tr><td><code>region12_indicator_matrix.csv</code></td><td>مقدار خام ۳۶ نماگر برای ۲۰ محله</td></tr>
<tr><td><code>region12_indicator_definitions.csv</code></td><td>تعریف، منبع، جهت و وزن ۳۶ نماگر</td></tr>
<tr><td><code>region12_population_mahalle.csv</code></td><td>جمعیت ۲۰ محله: سرشماری (GIS) و data.tehran.ir، بیکاری و سواد</td></tr>
<tr><td><code>region12_landuse_mahalle.csv</code></td><td>مساحت کاربری زمین به کد در هر محله (منطقه ۱۲/Land_use.shp)</td></tr>
<tr><td><code>region12_gis_repo_mahalle.csv</code></td><td>پوشش ۳۳ لایه GIS برای هر محله (شمار، مساحت، طول)</td></tr>
<tr><td><code>region12_gis_repo_inventory.csv</code></td><td>فهرست ۶۲ لایه مخزن GIS با رکورد و پوشش در منطقه ۱۲</td></tr>
</table>
<p class="small">تولید‌شده در {date.today().isoformat()} — داده © OpenStreetMap contributors، مجوز ODbL.</p>
</body></html>"""
if 'report_extra' in globals():
    report = report + report_extra
open(f"{OUT}/region12_report.html", "w", encoding="utf-8").write(report)

# ---------------------------------------------------------------- markdown
md = [f"# داده‌های منطقه ۱۲ شهرداری تهران\n",
      f"تاریخ: {stats['generated']}  \nمنبع: {stats['source']} (ODbL)\n",
      "## خلاصه\n",
      f"- مساحت: {stats['district_area_km2']:.2f} کیلومترمربع",
      f"- رکورد: {stats['total']:,} (دارای نام: {stats['named']:,})",
      f"- محله رسمی: {stats['official']} (۱۳ با چندضلعی، ۷ با نقطه شاخص) — ناحیه: {len(stats['zones'])}",
      f"- قطعه خیابان: {stats['streets']:,} — نام یکتا: {stats['street_names']:,} — طول: {stats['street_km']:,.1f} کیلومتر",
      f"- ساختمان: {stats['buildings']:,} — آدرس مستقل: {stats['addresses']:,}",
      f"- تلفن: {stats['with_phone']:,} — وبگاه: {stats['with_web']:,} — ساعت کاری: {stats['with_hours']:,}\n",
      "## محله‌های رسمی\n",
      "| محله | نوع | مساحت (km²) | رکورد | خیابان | طول معابر (km) |",
      "|---|---|---|---|---|---|"]
for n in OSTAS:
    area = f"{n['area_km2']:.2f}" if n["area_km2"] else "—"
    md.append(f"| {n['name']} | {n['kind']} | {area} | {n['pois']:,} | {n['streets']:,} | {n['street_km']:.1f} |")
md += ["\n## گروه‌ها\n", "| گروه | تعداد |", "|---|---|"]
for g, n in stats["groups"].items():
    md.append(f"| {g} | {n:,} |")
md += ["\n## ۱۰ نوع پرتکرار\n", "| گروه | نوع | تعداد |", "|---|---|---|"]
for c in stats["cats"][:10]:
    md.append(f"| {c['group']} | {c['cat']} | {c['n']:,} |")
md += ["\n## ۱۰ خیابان اصلی\n", "| خیابان | طول (km) |", "|---|---|"]
for n, l in stats["top_streets"][:10]:
    md.append(f"| {n} | {l / 1000:.2f} |")
md += ["\n## پروفایل محله‌ها و آثار ویکی‌داده\n",
       "| محله | رکورد | ثبت ملی | اثر ویکی‌داده | مقاله | تصویر |",
       "|---|---|---|---|---|---|"]
for p in prof:
    md.append(f"| {p['محله']} | {p['رکورد']:,} | {p['ثبت ملی']} | {p['اثر ویکی‌داده']} | "
              f"{p['مقاله ویکی‌پدیا']} | {p['تصویر']} |")
md += ["\n> این داده از OpenStreetMap است، نه گوگل مپ. استخراج انبوه از گوگل مپ مجاز نیست.\n"]
open(f"{OUT}/region12_summary.md", "w", encoding="utf-8").write("\n".join(md))
print("report + md written")
