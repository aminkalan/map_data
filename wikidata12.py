"""Join Wikidata landmarks to the District 12 OSM records.

Three join rules, from strongest to weakest:
  1. the OSM record carries the same Wikidata id,
     2. the names are equal after normalisation and the points are within 150 m,
  3. the names share most words and the points are within 60 m.

Each landmark is attached to at most one OSM record. Landmarks without a
match stay independent and become their own layer on the map.
"""
import json
import math
import re
import unicodedata

FIELDS = ("heritage", "wiki_article", "wiki_image")


def norm(s):
    """Normalise a Persian name for comparison."""
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    s = s.replace("ۀ", "ه").replace("أ", "ا").replace("إ", "ا")
    s = re.sub(r"[^\w\s]", " ", s)
    for w in ("خیابان", "کوچه", "میدان", "بزرگراه", "street", "st"):
        s = re.sub(rf"\b{w}\b", " ", s)
    return " ".join(s.split()).lower()


def _tokens(s):
    return {t for t in norm(s).split() if len(t) > 1}


def _dist(lat1, lon1, lat2, lon2):
    dy = (lat1 - lat2) * 111320.0
    dx = (lon1 - lon2) * 111320.0 * math.cos(math.radians(lat1))
    return math.hypot(dx, dy)


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def enrich(rows, marks, radius_m=60.0, name_radius_m=150.0, min_overlap=0.5):
    """Fill heritage/wiki fields on `rows` and mark each landmark with `matched_row`."""
    by_qid = {}
    for i, r in enumerate(rows):
        for q in re.split(r"[;,\s]+", r.get("wikidata") or ""):
            if len(q) > 1 and q[0] == "Q" and q[1:].isdigit():
                by_qid.setdefault(q, i)
    by_name = {}
    for i, r in enumerate(rows):
        n = norm(r.get("name"))
        if len(n) >= 4:
            by_name.setdefault(n, []).append(i)
    coords = [(float(r["lat"]), float(r["lon"])) for r in rows]
    tokens = [_tokens(r.get("name")) for r in rows]
    taken = set()

    for m in marks:
        m["matched_row"] = None
        i = by_qid.get(m["qid"])
        if i is None and m.get("name"):
            n = norm(m["name"])
            cands = [j for j in by_name.get(n, [])
                     if _dist(m["lat"], m["lon"], *coords[j]) <= name_radius_m]
            if cands:
                i = min(cands, key=lambda j: _dist(m["lat"], m["lon"], *coords[j]))
        if i is None and m.get("name"):
            mt = _tokens(m["name"])
            best = None
            if mt:
                for j in range(len(rows)):
                    if j in taken:
                        continue
                    d = _dist(m["lat"], m["lon"], *coords[j])
                    if d > radius_m:
                        continue
                    t = tokens[j]
                    if not t:
                        continue
                    overlap = len(mt & t) / len(mt | t)
                    if overlap < min_overlap:
                        continue
                    if best is None or overlap > best[0] or (
                            overlap == best[0] and d < best[1]):
                        best = (overlap, d, j)
            if best is not None:
                i = best[2]
        if i is None:
            continue
        r = rows[i]
        m["matched_row"] = i
        taken.add(i)
        if not r.get("heritage"):
            r["heritage"] = m.get("heritage") or ""
        if not r.get("wiki_article"):
            r["wiki_article"] = m.get("wikipedia") or ""
        if not r.get("wiki_image"):
            r["wiki_image"] = m.get("image") or ""
    return marks
