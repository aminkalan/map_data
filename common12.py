"""Shared labels, categories and helpers for the Tehran District 12 dataset.

The classification is the same as the one used for District 22 (04_build.py),
so both datasets stay comparable.
"""
import math

KEYS = {"amenity", "shop", "tourism", "leisure", "office", "healthcare", "historic",
        "craft", "sport", "public_transport", "railway", "aeroway", "emergency",
        "military", "power", "man_made", "religion", "landuse", "natural",
        "place", "highway", "barrier", "building", "waterway", "club", "company"}

FOOD = {"restaurant", "fast_food", "cafe", "food_court", "ice_cream", "bar", "pub",
        "biergarten", "canteen", "juice_bar"}
HEALTH = {"pharmacy", "hospital", "clinic", "dentist", "doctors", "laboratory",
          "veterinary", "blood_bank", "nursing_home", "social_facility", "childcare"}
EDU = {"school", "kindergarten", "college", "university", "language_school",
       "driving_school", "music_school", "prep_school", "training", "library",
       "research_institute", "public_bookcase"}
STAY = {"hotel", "hostel", "guest_house", "motel", "apartment", "chalet",
        "camp_site", "caravan_site", "alpine_hut"}
TOUR = {"attraction", "museum", "artwork", "viewpoint", "gallery", "zoo",
        "theme_park", "aquarium", "information", "picnic_site", "monument",
        "memorial", "archaeological_site", "castle"}
TRANSPORT = {"parking", "parking_space", "parking_entrance", "bus_station", "taxi",
             "fuel", "charging_station", "bicycle_parking", "bicycle_rental",
             "car_sharing", "motorcycle_parking", "ferry_terminal", "subway_entrance"}
SERVICE = {"bank", "atm", "bureau_de_change", "post_office", "money_transfer",
           "post_depot", "car_wash", "car_rental", "car_repair", "marketplace",
           "vending_machine", "toilets", "drinking_water", "shelter", "bench",
           "fountain", "clock", "telephone", "recycling", "internet_cafe",
           "laundry", "photo", "travel_agency", "funeral_hall", "public_bath"}
PUBLIC = {"townhall", "police", "fire_station", "courthouse", "embassy",
          "government", "ranger_station", "prison", "customs", "diplomatic",
          "public_building", "register_office", "post_office"}
LEISURE = {"park", "garden", "playground", "pitch", "sports_centre", "fitness_centre",
           "stadium", "swimming_pool", "track", "dog_park", "nature_reserve",
           "water_park", "bowling_alley", "horse_riding", "golf_course", "ice_rink",
           "amusement_arcade", "escape_game", "trampoline_park", "sports_hall"}

LABELS = {
    "restaurant": "رستوران", "fast_food": "فست‌فود", "cafe": "کافه", "food_court": "فودکورت",
    "ice_cream": "بستنی‌فروشی", "bar": "بار", "pub": "میخانه", "juice_bar": "آبمیوه‌بستنی",
    "canteen": "سلف‌سرویس",
    "pharmacy": "داروخانه", "hospital": "بیمارستان", "clinic": "درمانگاه", "dentist": "دندانپزشک",
    "doctors": "پزشک", "laboratory": "آزمایشگاه", "veterinary": "دامپزشک",
    "blood_bank": "بانک خون", "nursing_home": "خانه سالمندان",
    "school": "مدرسه", "kindergarten": "مهدکودک", "college": "کالج", "university": "دانشگاه",
    "language_school": "آموزشگاه زبان", "driving_school": "آموزشگاه رانندگی",
    "library": "کتابخانه", "training": "مرکز آموزشی", "music_school": "آموزشگاه موسیقی",
    "research_institute": "پژوهشکده",
    "hotel": "هتل", "hostel": "هاستل", "guest_house": "مهمان‌خانه", "motel": "متل",
    "apartment": "آپارتمان مسافرتی", "camp_site": "کمپینگ",
    "attraction": "جاذبه گردشگری", "museum": "موزه", "artwork": "اثر هنری",
    "viewpoint": "چشم‌انداز", "gallery": "گالری", "zoo": "باغ‌وحش", "theme_park": "شهربازی",
    "aquarium": "آکواریوم", "picnic_site": "محوطه پیک‌نیک", "monument": "یادمان",
    "memorial": "یادبود", "archaeological_site": "محوطه باستانی", "information": "مرکز اطلاع‌رسانی",
    "park": "پارک", "garden": "باغ", "playground": "زمین بازی", "pitch": "زمین ورزشی",
    "sports_centre": "مجموعه ورزشی", "fitness_centre": "باشگاه بدنسازی",
    "stadium": "ورزشگاه", "swimming_pool": "استخر", "track": "پیست",
    "sports_hall": "سالن ورزشی", "dog_park": "پارک سگ", "water_park": "پارک آبی",
    "bowling_alley": "بولینگ", "horse_riding": "اسب‌سواری",
    "parking": "پارکینگ", "bus_station": "پایانه اتوبوس", "bus_stop": "ایستگاه اتوبوس",
    "taxi": "تاکسی", "fuel": "پمپ بنزین", "charging_station": "ایستگاه شارژ خودرو",
    "bicycle_parking": "پارک دوچرخه", "bicycle_rental": "اجاره دوچرخه",
    "subway_entrance": "ورودی مترو", "station": "ایستگاه", "halt": "ایستگاه قطار",
    "motorcycle_parking": "پارک موتورسیکلت",
    "bank": "بانک", "atm": "خودپرداز", "bureau_de_change": "صرافی",
    "post_office": "اداره پست", "money_transfer": "حواله‌جات", "toilets": "سرویس بهداشتی",
    "drinking_water": "آب آشامیدنی", "car_wash": "کارواش", "car_repair": "تعمیرگاه خودرو",
    "car_rental": "اجاره خودرو", "marketplace": "بازار", "vending_machine": "فروشگاه خودکار",
    "telephone": "تلفن عمومی", "recycling": "بازیافت", "internet_cafe": "کافی‌نت",
    "laundry": "خشکشویی", "travel_agency": "آژانس مسافرتی", "shelter": "پناهگاه",
    "bench": "نیمکت", "fountain": "فواره", "clock": "ساعت شهری",
    "townhall": "شهرداری", "police": "کلانتری", "fire_station": "آتش‌نشانی",
    "courthouse": "دادگاه", "embassy": "سفارت", "government": "سازمان دولتی",
    "place_of_worship": "محل عبادت", "community_centre": "فرهنگسرا",
    "arts_centre": "مرکز هنری", "cinema": "سینما", "theatre": "تئاتر",
    "nightclub": "کلوب شبانه", "casino": "کازینو", "events_venue": "سالن رویداد",
    "bakery": "نانوایی", "butcher": "قصابی", "greengrocer": "میوه‌فروشی",
    "supermarket": "سوپرمارکت", "convenience": "بقالی", "clothes": "پوشاک",
    "shoes": "کیف و کفش", "electronics": "لوازم برقی", "mobile_phone": "موبایل",
    "hardware": "ابزارفروشی", "furniture": "مبلمان", "florist": "گل‌فروشی",
    "books": "کتاب‌فروشی", "stationery": "لوازم‌التحریر", "sports": "لوازم ورزشی",
    "jewelry": "طلا و جواهر", "beauty": "آرایشگاه زنانه", "hairdresser": "آرایشگاه",
    "car": "نمایشگاه خودرو", "car_parts": "لوازم یدکی", "doityourself": "ابزار و یراق",
    "optician": "عینک‌فروشی", "chemist": "شوینده و بهداشتی", "deli": "غذای آماده",
    "perfumery": "عطر و ادکلن", "pet": "لوازم حیوانات", "toys": "اسباب‌بازی",
    "dry_cleaning": "خشکشویی", "laundry_shop": "لباسشویی", "copyshop": "کپی و پرینت",
    "travel_agent": "آژانس مسافرتی", "wholesale": "عمده‌فروشی",
    "residential": "مسکونی", "commercial": "تجاری", "retail": "خرده‌فروشی",
    "industrial": "صناعتی", "school_building": "ساختمان مدرسه",
    "yes": "ساختمان", "house": "خانه", "apartments": "مجتمع مسکونی",
    "mosque": "مسجد", "church": "کلیسا", "synagogue": "کنیسه",
    "islamic": "اسلامی", "christian": "مسیحی",
    "fuel_station": "پمپ بنزین", "gas_station": "پمپ بنزین",
    "primary": "خیابان اصلی", "secondary": "خیابان", "tertiary": "خیابان محلی",
    "residential_road": "کوچه", "footway": "پیاده‌رو", "service": "راه دسترسی",
    "motorway": "بزرگراه", "trunk": "بزرگراه", "unclassified": "معبر",
    "office": "دفتر", "company": "شرکت", "it": "فناوری اطلاعات",
    "estate_agent": "مشاور املاک", "lawyer": "وکیل", "accountant": "حسابدار",
    "engineer": "مهندس مشاور", "insurance": "بیمه", "financial": "مالی",
    "educational_institution": "موسسه آموزشی", "government_office": "اداره",
}


def lab(v):
    if v is None:
        return ""
    return LABELS.get(v, v)


def classify(t):
    a = t.get("amenity"); s = t.get("shop"); to = t.get("tourism")
    le = t.get("leisure"); of = t.get("office"); hc = t.get("healthcare")
    hi = t.get("historic"); sp = t.get("sport"); pt = t.get("public_transport")
    rw = t.get("railway"); aw = t.get("aeroway"); land = t.get("landuse")
    nat = t.get("natural"); hw = t.get("highway"); bl = t.get("building")
    mw = t.get("man_made"); em = t.get("emergency"); rl = t.get("religion")
    if a in FOOD:
        return "خوراک و نوشیدنی", a
    if hc or a in HEALTH:
        return "سلامت و درمان", hc or a
    if a in EDU:
        return "آموزش", a
    if s:
        return "خرید و تجارت", s
    if to in STAY:
        return "اقامت", to
    if a in PUBLIC or of or em in {"police", "fire_station", "ambulance_station"}:
        return "اداری و عمومی", a or of or em
    if a in TRANSPORT or pt in {"platform", "station", "stop_position"} or rw or hw == "bus_stop" or aw in {"aerodrome", "terminal", "helipad"}:
        return "حمل‌ونقل", a or pt or rw or aw
    if a in SERVICE:
        return "خدمات شهری و مالی", a
    if a == "place_of_worship" or rl:
        return "مذهبی", a or ("محل عبادت " + (rl or ""))
    if to in TOUR or hi:
        return "گردشگری", to or hi
    if le or sp or a in {"cinema", "theatre", "nightclub", "community_centre", "arts_centre", "events_venue"}:
        return "ورزش، تفریح و فرهنگ", a or le or sp
    if le in LEISURE or land or nat:
        return "فضای سبز و کاربری زمین", le or land or nat
    if hw or t.get("barrier"):
        return "معابر و علائم ترافیکی", hw or t.get("barrier")
    if bl or mw or t.get("power") or t.get("military") or t.get("place"):
        return "ساختمان و عارضه", bl or mw or t.get("power") or t.get("place")
    if a:
        return "سایر خدمات", a
    return "سایر", ""


def gname(t):
    return (t.get("name:fa") or t.get("name") or t.get("name:en")
            or t.get("official_name") or t.get("brand") or "").strip()


EXTRA_KEYS = ["name:en", "name:fa", "alt_name", "old_name", "addr:street", "addr:housenumber",
              "addr:city", "addr:district", "addr:subdistrict", "addr:postcode", "addr:place",
              "phone", "mobile", "contact:phone", "website", "contact:website", "contact:email",
              "email", "opening_hours", "operator", "brand", "brand:fa", "cuisine", "capacity",
              "wheelchair", "religion", "denomination", "healthcare:speciality", "beds",
              "description", "wikipedia", "wikidata", "internet_access", "payment:cash",
              "payment:cards", "smoking", "outdoor_seating", "takeaway", "delivery",
              "level", "building:levels", "flats", "start_date", "image", "check_date"]


def hav(a, b):
    """Distance in meters between two (lon, lat) tuples."""
    R = 6371008.8
    lon1, lat1 = a
    lon2, lat2 = b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def poly_area_m2(poly):
    """Approximate area in square meters for a small lon/lat polygon."""
    c = poly.centroid
    return poly.area * (111320.0 * math.cos(math.radians(c.y))) * 110574.0


def polygonal(geom):
    """Keep only the polygonal part of a geometry (clipping can leave lines)."""
    from shapely.ops import unary_union
    if geom is None or geom.is_empty:
        return None
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    parts = [g for g in getattr(geom, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(parts) if parts else None
