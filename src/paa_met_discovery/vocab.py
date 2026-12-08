"""Standard vocabularies: the Getty AAT concepts of an object (the staging graph's lookup, plus the Met's tag
links) and the AAT concepts a free text names, so two records can be compared by shared concepts."""
from __future__ import annotations

import re
import sys

from .config import ROOT

sys.path.insert(0, str(ROOT))
from met_harvester import aat  # noqa: E402  (the paa_graph_kb lookup tables, copied in this repository)

_TABLES = {"object_types": aat.OBJECT_TYPES, "materials": aat.MATERIALS, "techniques": aat.TECHNIQUES,
           "cultures": aat.CULTURES, "classifications": aat.CLASSIFICATIONS}
# every term of the tables, longest first, as whole words
_TERMS = sorted({(t, i) for tab in _TABLES.values() for t, i in tab.items() if len(t) >= 4}, key=lambda x: -len(x[0]))
_RX = re.compile(r"\b(" + "|".join(re.escape(t) for t, _ in _TERMS) + r")\b", re.I)
_ID = {t.lower(): i for t, i in _TERMS}


def of_object(r: dict) -> set[str]:
    """AAT IDs of a Met record: object name, medium, culture, classification (exact table lookups, as staging does)
    and the AAT URLs of its subject tags."""
    out = set()
    for term, cat in ((r.get("objectName"), "object_types"), (r.get("medium"), "materials"),
                      ((r.get("culture") or "").split(",")[-1].strip(), "cultures"), (r.get("classification"), "classifications")):
        t = (term or "").lower().strip()
        if t and t in _TABLES[cat]:
            out.add(_TABLES[cat][t])
        elif t:
            out |= of_text(t)
    for tag in r.get("tags") or []:
        if isinstance(tag, dict) and tag.get("AAT_URL"):
            out.add(tag["AAT_URL"].rstrip("/").split("/")[-1])
    return out


def of_text(text: str) -> set[str]:
    return {_ID[m.group(1).lower()] for m in _RX.finditer(text or "")}


def overlap(a: set[str], b: set[str]) -> float | None:
    """Share of the object's concepts that the record also names; None when the record names none."""
    if not a or not b:
        return None
    return len(a & b) / len(a)
