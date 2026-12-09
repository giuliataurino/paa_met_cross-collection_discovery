"""Stage 6: write what docs/related.html reads: related.json.gz (records, objects, links) and meta.json."""
from __future__ import annotations

import datetime as dt
import gzip
import json
from collections import Counter

from .config import EXACT, LIT_WEIGHTS, MIN_CONF, MODEL, PART_LABELS, PUBLISH, TYPES, WEIGHTS

FIELDS = ["objectID", "record", "confidence (1 for exact)", "exact kind (0 = scored)", "evidence parts", "photo hash distance",
          "shared names", "passage", "counterfactual", "editorial locator or stock number", "reasoning (provenance)"]


def write(objs: list[dict], recs: list[dict], rows: list) -> dict:
    used = sorted({r[1] for r in rows})
    remap = {e: i for i, e in enumerate(used)}
    links = [[r[0], remap[r[1]]] + r[2:] for r in rows]
    keep = ("source", "id", "title", "date", "url", "collection", "image", "type", "work", "locator")
    out_ext = [{k: recs[e][k] for k in keep if recs[e].get(k)} | {"text": recs[e]["text"][:400], "ocr": bool(recs[e].get("ocr"))}
               | ({"extra": recs[e]["extra"]} if recs[e].get("extra") else {}) for e in used]
    linked = {r[0] for r in rows}
    info = {o["id"]: [o["acc"], o["title"], o["text"][:300], o["picture"], o["tax"], o.get("credit", "")] for o in objs if o["id"] in linked}
    data = {"external": out_ext, "links": links, "objects": info, "fields": FIELDS, "exact_kinds": EXACT, "types": TYPES,
            "weights": WEIGHTS, "literary_weights": LIT_WEIGHTS, "parts": PART_LABELS}
    PUBLISH.mkdir(parents=True, exist_ok=True)
    (PUBLISH / "related.json.gz").write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), compresslevel=9, mtime=0))
    T = lambda r: out_ext[remap[r[1]]].get("type", "")
    exact = [r for r in rows if r[3]]
    scored = [r for r in rows if not r[3]]
    extra = Counter(k for e in used if recs[e]["source"] == "paa" for k in recs[e].get("extra", {}))
    meta = {"built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"), "model": MODEL, "weights": WEIGHTS,
            "harvested": dict(Counter(e["source"] for e in recs)), "with_full_text": sum(1 for e in recs if e.get("ocr")),
            "with_picture": sum(1 for e in recs if e.get("image")), "links": len(rows), "objects_with_candidates": len(linked),
            "objects_with_exact": len({r[0] for r in exact if r[3] != 4}),
            "exact": {EXACT[k]: sum(1 for r in exact if r[3] == k) for k in EXACT},
            "scored": len(scored), "by_type": {t: {"records": len({r[1] for r in rows if T(r) == t}), "links": sum(1 for r in rows if T(r) == t),
                                                   "exact": sum(1 for r in exact if T(r) == t)} for t in TYPES},
            "counterfactual": {"exact_by_identifier": sum(1 for r in exact if r[3] in (1, 2, 3)),
                               "exact_also_found_without_identifier": sum(1 for r in exact if r[8] == "found"),
                               "scored": len(scored), "scored_robust": sum(1 for r in scored if isinstance(r[8], list) and not r[8]),
                               "scored_hinging_on": dict(Counter(p for r in scored if isinstance(r[8], list) for p in r[8]))},
            "editorial": {"citations": sum(1 for r in exact if r[3] == 5), "bapd_via_wikidata": sum(1 for r in exact if r[3] == 6),
                          "cva_scope_candidates": sum(1 for r in scored if recs[r[1]].get("work", "").startswith("CVA")),
                          "vases_with_taxonomy": sum(1 for o in objs if o["tax"])},
            "provenance": {"brummer_cards": sum(1 for e in recs if e["source"] == "brummer" and e["type"] == "provenance"),
                           "with_photograph": sum(1 for e in recs if e["source"] == "brummer" and e.get("image")),
                           "with_buyer": sum(1 for e in recs if e["source"] == "brummer" and "sold to" in e.get("extra", {})),
                           "sold_to_the_met": sum(1 for e in recs if e["source"] == "brummer" and "metropolitan" in e.get("extra", {}).get("sold to", "").lower()),
                           "exact": sum(1 for r in exact if recs[r[1]]["source"] == "brummer"),
                           "scored": sum(1 for r in scored if recs[r[1]]["source"] == "brummer" and recs[r[1]]["type"] == "provenance"),
                           "cards_matched": len({r[1] for r in rows if recs[r[1]]["source"] == "brummer" and recs[r[1]]["type"] == "provenance"}),
                           "exhibitions_from_cards": sum(1 for r in rows if recs[r[1]]["source"] == "brummer" and recs[r[1]]["type"] == "exhibition history")},
            "exhibition_records": sum(1 for e in recs if e.get("type") == "exhibition history"),
            "perseus_aa_records": sum(1 for e in used if recs[e]["source"] == "paa"), "perseus_aa_fields": dict(extra),
            "thresholds": {"min_confidence": MIN_CONF}}
    (PUBLISH / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("links", "exact", "scored", "by_type", "editorial")}, indent=1), flush=True)
    return meta
