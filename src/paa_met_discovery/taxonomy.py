"""Vase taxonomy and editorial references (Beazley, Corpus Vasorum Antiquorum).

Beazley's classification of Greek painted pottery (fabric, technique, shape, painter or group, with qualifiers such
as "manner of" or "near") is the editorial standard for vases: the Beazley Archive Pottery Database (BAPD) and the
Corpus Vasorum Antiquorum (CVA) both use it. This module

  - reads that taxonomy from a Met record (culture -> fabric, object name -> shape, artist fields -> attribution
    and qualifier, period) and from free text (a catalogue entry, an article, an OCR page);
  - compares two taxonomies (agreement, and conflicts such as Attic against Corinthian);
  - finds editorial citations in text: Beazley's lists (ABV, ARV2, Paralipomena, Addenda), BAPD vase numbers and
    CVA fascicule and plate references, normalised so that "ARV² 1358.3" and "ARV2, 1358, 3" are one locator;
  - describes the Met's own CVA fascicules, so a vase can be proposed for the fascicule whose scope it fits.

BAPD and CVA content is not harvested: the BAPD's text is CARC's copyright and its site gates automated access.
Records here cite them and link to them.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- fabric (from the Met culture field)
FABRICS = [  # (pattern in culture or text, Beazley-style fabric)
    (r"\battic\b|\bathenian\b", "Attic"), (r"\bcorinthian\b|\bprotocorinthian\b", "Corinthian"), (r"\blaconian\b", "Laconian"),
    (r"\bboeotian\b", "Boeotian"), (r"\beuboean\b", "Euboean"), (r"\bchalcidian\b", "Chalcidian"), (r"\bapulian\b", "Apulian"),
    (r"\blucanian\b", "Lucanian"), (r"\bcampanian\b", "Campanian"), (r"\bpaestan\b", "Paestan"), (r"\bsicilian\b|\bsiceliot\b", "Sicilian"),
    (r"\betrusco-corinthian\b", "Etrusco-Corinthian"), (r"\betruscan\b", "Etruscan"), (r"\beast greek\b|\bionian\b|\brhodian\b", "East Greek"),
    (r"\bcypriot\b|\bcyprus\b", "Cypriot"), (r"\bminoan\b", "Minoan"), (r"\bmycenaean\b", "Mycenaean"), (r"\barretine\b", "Arretine"),
    (r"\blydian\b", "Lydian"), (r"\bhadra\b", "Hadra"), (r"\bdaunian\b", "Daunian")]
# ---------------------------------------------------------------- technique (only text states it)
TECHNIQUES = [(r"\bred[- ]figure[d]?\b", "red-figure"), (r"\bblack[- ]figure[d]?\b", "black-figure"), (r"\bwhite[- ]ground\b", "white-ground"),
              (r"\bblack[- ]glaze[d]?\b|\bblack gloss\b", "black-glaze"), (r"\bsix'?s technique\b", "Six's technique"),
              (r"\bgeometric\b", "Geometric"), (r"\bprotoattic\b|\bproto-attic\b", "Protoattic"), (r"\barretine\b|\bterra sigillata\b", "relief ware")]
# ---------------------------------------------------------------- shape (Beazley/BAPD shape names)
SHAPES = [
    (r"panathenaic", "AMPHORA, PANATHENAIC"), (r"neck[- ]amphor", "AMPHORA, NECK"), (r"nolan", "AMPHORA, NOLAN"), (r"amphoriskos", "AMPHORISKOS"),
    (r"amphora|amphorae", "AMPHORA"), (r"pelike", "PELIKE"), (r"kalpis", "HYDRIA, KALPIS"), (r"hydria", "HYDRIA"), (r"stamnos", "STAMNOS"),
    (r"calyx[- ]krater", "KRATER, CALYX"), (r"column[- ]krater", "KRATER, COLUMN"), (r"volute[- ]krater", "KRATER, VOLUTE"),
    (r"bell[- ]krater", "KRATER, BELL"), (r"krater", "KRATER"), (r"dinos", "DINOS"), (r"psykter", "PSYKTER"), (r"loutrophoros", "LOUTROPHOROS"),
    (r"lebes gamikos", "LEBES GAMIKOS"), (r"squat lekythos", "LEKYTHOS, SQUAT"), (r"lekythos|lekythoi", "LEKYTHOS"), (r"alabastron", "ALABASTRON"),
    (r"aryballos", "ARYBALLOS"), (r"oinochoe|chous", "OINOCHOE"), (r"olpe", "OLPE"), (r"band[- ]cup", "CUP, BAND"), (r"lip[- ]cup", "CUP, LIP"),
    (r"eye[- ]cup", "CUP, EYE"), (r"kylix|kylikes|\bcup\b", "CUP"), (r"skyphos|skyphoi", "SKYPHOS"), (r"kantharos", "KANTHAROS"),
    (r"kyathos", "KYATHOS"), (r"mastoid", "MASTOID"), (r"rhyton", "RHYTON"), (r"pyxis|pyxides", "PYXIS"), (r"lekanis", "LEKANIS"),
    (r"exaleiptron|plemochoe", "EXALEIPTRON"), (r"askos", "ASKOS"), (r"plate|pinax", "PLATE"), (r"phiale", "PHIALE"), (r"lekane", "LEKANE"),
    (r"kothon", "EXALEIPTRON"), (r"juglet|jug", "JUG")]
# ---------------------------------------------------------------- attribution qualifiers (Beazley's vocabulary)
QUALIFIERS = [(r"manner of", "MANNER OF"), (r"near", "NEAR"), (r"circle of", "CIRCLE OF"), (r"workshop of", "WORKSHOP OF"),
              (r"school of", "SCHOOL OF"), (r"follower of", "FOLLOWER OF"), (r"close in style|recalls|related to|compare", "COMPARE"),
              (r"signed by", "SIGNED"), (r"attributed|assigned", "ATTRIBUTED")]


def _first(pats, text: str) -> str:
    t = (text or "").lower()
    for p, v in pats:
        if re.search(p, t):
            return v
    return ""


def painter_key(name: str) -> str:
    """'the Antiphon Painter' -> 'antiphon painter', for comparing attributions."""
    n = re.sub(r"^(the|an?|attributed to|manner of|near)\s+", "", (name or "").lower().strip())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", n)).strip()


def _shape(name: str, title: str) -> str:
    """The more specific of the shapes the object name and the title give ("Amphora" + "neck-amphora" -> AMPHORA, NECK)."""
    a, b = _first(SHAPES, name), _first(SHAPES, title)
    if a and b and b != a and b.split(",")[0] == a.split(",")[0] and "," in b:
        return b
    return a or b


def from_met(r: dict) -> dict:
    """Taxonomy of a Met vase record (API snapshot field names). Empty for objects that are not vases."""
    if (r.get("classification") or "") not in ("Vases", "Miscellaneous-Stone Vases") and "vase" not in (r.get("classification") or "").lower():
        return {}
    painter = r.get("artistDisplayName") or ""
    return {k: v for k, v in {
        "fabric": _first(FABRICS, r.get("culture") or ""),
        "technique": _first(TECHNIQUES, " ".join(str(r.get(k) or "") for k in ("title", "objectName", "period"))),
        "shape": _shape(r.get("objectName") or "", r.get("title") or ""),
        "painter": painter_key(painter) if painter else "",
        "qualifier": _first(QUALIFIERS, r.get("artistPrefix") or "") if painter else "",
        "fragment": "fragment" if re.search(r"fragment", (r.get("objectName") or "") + (r.get("title") or ""), re.I) else "",
    }.items() if v}


PAINTER_IN_TEXT = re.compile(r"\b(?:the\s+)?((?:[A-Z][\w'’-]+\s+){1,3}(?:Painter|Group|Class|Potter))\b")


def from_text(text: str) -> dict:
    """Taxonomy stated in free text: the facets a catalogue entry or article names."""
    t = text or ""
    painters = [painter_key(m.group(1)) for m in PAINTER_IN_TEXT.finditer(t)]
    return {k: v for k, v in {"fabric": _first(FABRICS, t), "technique": _first(TECHNIQUES, t), "shape": _first(SHAPES, t),
                              "painters": sorted(set(painters))[:12]}.items() if v}


def agreement(obj: dict, rec: dict) -> float | None:
    """How far a record's stated taxonomy agrees with an object's: matches minus conflicts over the facets both
    state, 0..1; None when they share no facet (nothing to compare)."""
    score, n = 0.0, 0
    for f, w in (("fabric", 1.0), ("technique", 1.0), ("shape", 1.0)):
        if obj.get(f) and rec.get(f):
            n += w
            if obj[f] == rec[f] or obj[f].split(",")[0] == rec[f].split(",")[0]:
                score += w if obj[f] == rec[f] else 0.6 * w
            else:
                score -= w
    if obj.get("painter") and rec.get("painters"):
        n += 1.5
        score += 1.5 if obj["painter"] in rec["painters"] else -0.5
    if not n:
        return None
    return max(0.0, min(1.0, score / n))


# ---------------------------------------------------------------- editorial citations
CITATIONS = [  # (work, pattern); the groups give the locator
    ("ABV", r"\bABV\.?\s*(\d{1,4})(?:[.,]\s*(\d{1,3}))?"),
    ("ARV2", r"\bARV\s*(?:2|²|\(2\)|\s2nd ed\.?)\s*,?\s*(\d{1,4})(?:[.,]\s*(\d{1,3}))?"),
    ("Paralipomena", r"\bPara(?:lipomena)?\.?\s*(\d{1,4})(?:[.,]\s*(\d{1,3}))?"),
    ("Addenda2", r"\b(?:Beazley\s+)?Add(?:enda)?\.?\s*(?:2|²|\(2\))\s*,?\s*(\d{1,4})"),
    ("BAPD", r"\b(?:BAPD|Beazley\s+Archive(?:\s+(?:Pottery\s+Database|database))?|BA)\s*(?:no\.?|number|#)?\s*(\d{4,7})\b"),
    ("CVA", r"\bCVA\s*,?\s*(?:New\s+York|Metropolitan(?:\s+Museum)?|USA|U\.S\.A\.)\s*(?:,\s*Metropolitan\s+Museum)?\s*(?:fasc\.?\s*)?(\d{1,2})"
            r"(?:\s*\((?:USA|U\.S\.A\.)\s*(\d{1,2})\))?(?:[^.;]{0,24}?\bpls?\.?\s*(\d{1,3}(?:[.,]\s*\d{1,2})?))?"),
]
WORKS = {
    "ABV": ("Beazley, J.D., Attic Black-figure Vase-painters (Oxford, 1956)", "https://www.beazley.ox.ac.uk/carc/pottery"),
    "ARV2": ("Beazley, J.D., Attic Red-figure Vase-painters, 2nd edition (Oxford, 1963)", "https://www.beazley.ox.ac.uk/carc/pottery"),
    "Paralipomena": ("Beazley, J.D., Paralipomena (Oxford, 1971)", "https://www.beazley.ox.ac.uk/carc/pottery"),
    "Addenda2": ("Carpenter, T.H., Beazley Addenda, 2nd edition (Oxford, 1989)", "https://www.beazley.ox.ac.uk/carc/pottery"),
    "BAPD": ("Beazley Archive Pottery Database (Classical Art Research Centre, Oxford)", "https://www.beazley.ox.ac.uk/xdb/ASP/searchOpen.asp"),
}
# the Met's CVA fascicules: Met number -> (USA number, title, author, year, scope as taxonomy)
CVA_MET = {
    1: (9, "Arretine relief ware", "Christine Alexander", "1943", {"fabric": "Arretine"}),
    2: (11, "Attic black-figured kylikes", "Gisela M. A. Richter", "1953", {"fabric": "Attic", "shape": "CUP", "technique": "black-figure"}),
    3: (12, "Attic black-figured amphorae", "Dietrich von Bothmer", "1963", {"fabric": "Attic", "shape": "AMPHORA", "technique": "black-figure"}),
    4: (16, "Attic black-figured neck-amphorae", "Mary B. Moore and Dietrich von Bothmer", "1976", {"fabric": "Attic", "shape": "AMPHORA, NECK", "technique": "black-figure"}),
    5: (37, "Greek Geometric and Protoattic pottery", "Mary B. Moore", "2004", {"period": ("Geometric", "Protoattic"), "fabric": "Attic"}),
}
USA_TO_MET = {usa: met for met, (usa, *_rest) in CVA_MET.items()}


def citations(text: str) -> list[tuple[str, str, int]]:
    """Editorial citations in a text: (work, normalised locator, position). CVA locators name the Met fascicule."""
    out = []
    for work, pat in CITATIONS:
        for m in re.finditer(pat, text or "", re.I if work in ("CVA", "BAPD") else 0):
            g = [x for x in m.groups() if x]
            if work == "CVA":
                fasc = int(m.group(1))
                met = USA_TO_MET.get(int(m.group(2))) if m.group(2) else (fasc if fasc in CVA_MET else USA_TO_MET.get(fasc))
                if not met:
                    continue
                loc = f"Met {met}" + (f", pl. {re.sub(r'[.,]\s*', '.', m.group(3))}" if m.group(3) else "")
                out.append((f"CVA{met}", loc, m.start()))
            else:
                out.append((work, ".".join(g[:2]) if work != "BAPD" else g[0], m.start()))
    return out


def accession_year(acc: str) -> int | None:
    """Year a Met accession number was given: 1989.281.62 -> 1989; 06.1021 -> 1906; 74.51.1 -> 1874 (the Met wrote
    two-digit years until 1970, and its first accessions are from 1870)."""
    m = re.match(r"\s*(\d{2,4})\.", acc or "")
    if not m:
        return None
    y = int(m.group(1))
    return y if y >= 1870 else (1800 + y if y >= 70 else 1900 + y)


def cva_scope_fit(obj: dict, period: str = "", acc: str = "") -> list[tuple[int, float]]:
    """Met CVA fascicules whose scope the vase fits, with how fully (0..1); technique is unknown for Met records,
    so a fit on fabric and shape is a candidate, never an exact match. A vase accessioned after a fascicule was
    published cannot be in it."""
    out = []
    year = accession_year(acc)
    for met, (_usa, _t, _a, published, scope) in CVA_MET.items():
        if year and published and year > int(published):
            continue
        want = {k: v for k, v in scope.items() if k != "technique"}
        hit = 0.0
        for k, v in want.items():
            if k == "period":
                hit += 1.0 if any(p.lower() in (period or "").lower() for p in v) else 0.0
            elif obj.get(k) == v:
                hit += 1.0
            elif k == "shape" and "," not in v and obj.get(k, "").split(",")[0] == v and obj.get(k) != "AMPHORA, NECK":
                hit += 1.0  # the shape family (band-cups and lip-cups are kylikes; neck-amphorae have their own fascicule)
        if want and hit / len(want) >= 0.99:
            # the Met records never state the technique, so a black-figure fascicule is only a weak candidate
            conf = 0.7 if not scope.get("technique") else (0.6 if obj.get("technique") == scope["technique"] else 0.4)
            out.append((met, conf - (0.05 if obj.get("fragment") else 0.0)))
    return out
