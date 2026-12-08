"""Stage 5 (optional): evaluation.

Automatic, with no one's time: the exact matches are a gold standard for the rest of the matcher. For a sample of
records whose object is known by an identifier (object ID or accession number), the identifier is hidden and the
record is matched against every object by the scored evidence alone; where does the true object rank? Reported per
kind of exact match, per source, and for growing sets of evidence (meaning; + names; + vocabulary and taxonomy;
+ full text and image), so each kind of evidence shows what it adds. Calibration: among scored candidates for
records with a known object, how often a candidate of a given confidence is the right object.

Manual, with a curator: --sample N writes a review sheet (a stratified sample of candidates by information type,
source and confidence); --judged FILE reads it back with a judgement column (yes / no / unsure) and reports
precision by type, source and confidence.

Writes docs/data/related/evaluation.json (and review_sample.csv).
"""
from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from pathlib import Path

import numpy as np

from .config import FACET_WEIGHTS, GENERIC, MIN_CONF, PUBLISH
from .match import SCORED, Context, confidence

VARIANTS = {"meaning": ("meaning",), "+ names": ("meaning", "names"), "+ vocabulary, taxonomy": ("meaning", "names", "vocab", "taxonomy"),
            "all evidence": ("meaning", "names", "vocab", "taxonomy", "text", "image")}
BINS = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01]


def _group_scores(c: Context, ei: int) -> np.ndarray:
    r = c.R[ei]
    desc = c.G @ r
    num = np.zeros_like(desc)
    den = np.zeros_like(desc)
    for f, w in FACET_WEIGHTS.items():
        has = c.F[f].any(1)
        num += np.where(has, w * (c.F[f] @ r), 0)
        den += np.where(has, w, 0)
    fac = np.where(den > 0, num / np.maximum(den, 1e-9), desc)
    return 0.5 * desc + 0.5 * fac


def automatic(c: Context, rows: list, per_kind: int = 400, top_groups: int = 150, seed: int = 13) -> dict:
    rng = random.Random(seed)
    gold = defaultdict(set)
    for r in rows:
        if r[3] in (1, 2, 3) and c.recs[r[1]]["source"] in SCORED:
            gold[r[1]].add(r[0])
    byid = {o["id"]: i for i, o in enumerate(c.objs)}
    kinds = defaultdict(list)
    for r in rows:
        if r[3] in (1, 2, 3) and r[1] in gold and len(gold[r[1]]) == 1:
            kinds[r[3]].append((r[1], r[0]))
    sample = []
    for k, lst in kinds.items():
        lst = sorted(set(lst))
        rng.shuffle(lst)
        sample += [(k, ei, oid) for ei, oid in lst[:per_kind]]
    res = defaultdict(lambda: defaultdict(list))
    for kind, ei, oid in sample:
        s = _group_scores(c, ei)
        top = np.argsort(-s)[:top_groups]
        cands = [oi for g in top for oi in c.gmembers[g][:GENERIC]]
        true = byid[oid]
        if true not in cands:
            cands.append(true)
        parts = {oi: c.parts(oi, ei)[0] for oi in cands}
        for name, use in VARIANTS.items():
            sc = {oi: confidence({k: v for k, v in p.items() if k in use}) for oi, p in parts.items()}
            t = sc[true]
            higher = sum(1 for v in sc.values() if v > t + 1e-9)
            ties = sum(1 for v in sc.values() if abs(v - t) <= 1e-9) - 1
            rank = higher + 1 + ties / 2  # expected rank among equal scores (many objects share a description)
            if c.gid(true) not in set(top.tolist()):
                rank = max(rank, top_groups)  # not retrieved by the first stage
            for key in (f"kind {kind}", f"source {c.recs[ei]['source']}", "all"):
                res[key][name].append(rank)
    summary = {}
    for key, by in res.items():
        summary[key] = {name: {"n": len(rk), "recall@1": round(float(np.mean([r <= 1 for r in rk])), 3),
                               "recall@10": round(float(np.mean([r <= 10 for r in rk])), 3),
                               "mrr": round(float(np.mean([1 / r for r in rk])), 3)} for name, rk in by.items()}
    # calibration: scored candidates for records with a known object
    cal = defaultdict(lambda: [0, 0])
    for r in rows:
        if not r[3] and r[1] in gold:
            b = next(i for i in range(len(BINS) - 1) if BINS[i] <= r[2] < BINS[i + 1]) if r[2] >= BINS[0] else None
            if b is not None:
                cal[b][0] += 1
                cal[b][1] += r[0] in gold[r[1]]
    calibration = [{"from": BINS[b], "to": min(1.0, BINS[b + 1]), "candidates": n, "correct": k, "precision": round(k / n, 3) if n else None}
                   for b, (n, k) in sorted(cal.items())]
    return {"sample": len(sample), "by": summary, "calibration": calibration, "variants": list(VARIANTS),
            "kinds": {"kind 1": "object ID", "kind 2": "accession in metadata", "kind 3": "accession in full text"}}


def sample_sheet(rows: list, recs: list, objs_by_id: dict, n: int, path: Path, seed: int = 7) -> int:
    rng = random.Random(seed)
    strata = defaultdict(list)
    for r in rows:
        e = recs[r[1]]
        b = "exact" if r[3] else f"{int(r[2] * 10) / 10:.1f}"
        strata[(e.get("type", ""), e["source"], b)].append(r)
    keys = sorted(strata)
    take = max(1, n // max(1, len(keys)))
    picked = [r for k in keys for r in rng.sample(strata[k], min(take, len(strata[k])))][:n]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["objectID", "accession", "object", "record", "record_url", "source", "type", "exact", "confidence", "evidence", "passage", "judgement (yes/no/unsure)", "note"])
        for r in picked:
            o, e = objs_by_id.get(r[0], {}), recs[r[1]]
            w.writerow([r[0], o.get("acc", ""), o.get("title", ""), e["title"], e["url"], e["source"], e.get("type", ""), r[3], r[2],
                        json.dumps(r[4]), (r[7] or "")[:300], "", ""])
    return len(picked)


def judged(path: Path) -> dict:
    by = defaultdict(lambda: [0, 0, 0])
    for row in csv.DictReader(path.open(encoding="utf-8")):
        j = (row.get("judgement (yes/no/unsure)") or "").strip().lower()
        if j not in ("yes", "no", "unsure"):
            continue
        b = "exact" if row["exact"] not in ("0", "") else f"{float(row['confidence']):.1f}"
        for key in (f"type {row['type']}", f"source {row['source']}", f"confidence {b}", "all"):
            by[key][0] += j == "yes"
            by[key][1] += j == "no"
            by[key][2] += j == "unsure"
    return {k: {"yes": y, "no": n, "unsure": u, "precision": round(y / (y + n), 3) if y + n else None} for k, (y, n, u) in sorted(by.items())}


def write(auto: dict | None, manual: dict | None, sheet: int | None) -> None:
    path = PUBLISH / "evaluation.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    if auto is not None:
        old["automatic"] = auto
    if manual is not None:
        old["manual"] = manual
    if sheet is not None:
        old["review_sample"] = {"rows": sheet, "file": "review_sample.csv"}
    old["min_confidence"] = MIN_CONF
    PUBLISH.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(old, indent=1) + "\n", encoding="utf-8")
