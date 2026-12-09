"""Stage 1: the department's objects, with everything matching needs.

Each object gets its identifiers (object ID, accession number and its variants, Wikidata item), its facets as in the
department's vector space (what, subject, material, culture, period, maker), its Getty AAT concepts, its vase
taxonomy (fabric, shape, attribution) and its picture. The API snapshot is used where it has the object (it carries
tags with their AAT and Wikidata links, images and Wikidata items); the Open Access list fills in the rest.
"""
from __future__ import annotations

import gzip
import json
import re

from . import taxonomy, vocab
from .config import OBJECTS_CSV, SNAPSHOT


def snapshot() -> dict[int, dict]:
    out = {}
    man = SNAPSHOT / "manifest.json"
    if man.exists():
        for p in json.loads(man.read_text())["parts"]:
            for line in gzip.decompress((SNAPSHOT / p["file"]).read_bytes()).decode("utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    out[r["objectID"]] = r
    return out


def _from_csv(row: list) -> dict:
    """An Open Access list row, in API field names."""
    tags = row[18] if len(row) > 18 and isinstance(row[18], list) else []
    return {"objectID": row[0], "accessionNumber": row[1], "title": row[2], "objectName": row[3], "classification": row[4],
            "culture": row[5], "period": row[6], "objectDate": row[7], "objectBeginDate": row[8], "objectEndDate": row[9],
            "medium": row[10], "tags": [{"term": t} for t in tags], "artistPrefix": row[20] if len(row) > 20 else "",
            "artistDisplayName": row[21] if len(row) > 21 else ""}


def own_title(r: dict) -> str:
    """The title's own words: what is left after removing medium, object name and filler (45% of titles are only
    medium + object name)."""
    drop = set(re.findall(r"[a-z]+", ((r.get("medium") or "") + " " + (r.get("objectName") or "")).lower()))
    drop |= {"fragment", "fragments", "of", "a", "an", "and", "with", "the", "rim", "body", "base", "handle", "part"}
    return " ".join(w for w in re.findall(r"[a-z][a-z'-]+", (r.get("title") or "").lower()) if w not in drop)


def facets(r: dict) -> dict[str, str]:
    tags = ", ".join(t.get("term", "") for t in (r.get("tags") or []) if isinstance(t, dict))
    return {"what": " — ".join(x for x in (r.get("objectName"), r.get("classification")) if x),
            "subject": "; ".join(x for x in (own_title(r), tags) if x),
            "material": r.get("medium") or "", "culture": r.get("culture") or "",
            "period": "; ".join(x for x in (r.get("period"), r.get("objectDate")) if x),
            "maker": " ".join(x for x in (r.get("artistPrefix"), r.get("artistDisplayName")) if x)}


def size_cm(r: dict) -> float | None:
    """The object's largest measurement in cm (height, length, width or diameter), from the API's measurements."""
    vals = []
    for m in r.get("measurements") or []:
        for k, v in ((m or {}).get("elementMeasurements") or {}).items():
            if k in ("Height", "Length", "Width", "Diameter", "Depth") and isinstance(v, (int, float)) and v > 0:
                vals.append(float(v))
    return max(vals) if vals else None


def accession_year(r: dict) -> int | None:
    y = str(r.get("accessionYear") or "")
    if re.fullmatch(r"\d{4}", y):
        return int(y)
    return taxonomy.accession_year(r.get("accessionNumber") or "")


def load() -> list[dict]:
    snap = snapshot()
    rows = json.loads(OBJECTS_CSV.read_text(encoding="utf-8"))
    objs = []
    for row in rows:
        r = snap.get(row[0]) or _from_csv(row)
        f = facets(r)
        tags = [t.get("term", "") for t in (r.get("tags") or []) if isinstance(t, dict)]
        text = ". ".join(x for x in (r.get("title"), r.get("objectName"), r.get("culture"), r.get("period"), r.get("objectDate"),
                                      r.get("medium"), r.get("artistDisplayName"), ", ".join(tags)) if x)
        objs.append({"id": r["objectID"], "acc": r.get("accessionNumber") or "", "title": r.get("title") or r.get("objectName") or "",
                     "text": text, "facets": f, "tags": tags, "period": r.get("period") or "",
                     "vocab": sorted(vocab.of_object(r)), "tax": taxonomy.from_met(r),
                     "picture": r.get("primaryImageSmall") or "", "wikidata": r.get("objectWikidata_URL") or "",
                     "credit": r.get("creditLine") or "", "acc_year": accession_year(r), "size": size_cm(r),
                     "in_snapshot": r["objectID"] in snap})
    return objs
