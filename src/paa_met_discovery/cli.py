"""Command line: python -m paa_met_discovery STAGE [options]

  objects    the department's objects with identifiers, facets, AAT concepts and vase taxonomy (out/objects.json)
  harvest    records from the sources (out/records/<source>.jsonl); --only cdm brummer ia jstor paa scaife
  images     image fingerprints (out/images.npz)
  match      exact matches, then scored candidates; publish docs/data/related/; --evaluate to also evaluate
  evaluate   evaluation only (reuses the last match); --sample N writes a review sheet, --judged FILE scores one
  run        objects, harvest, images, match and evaluate
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import PUBLISH, RECORDS, WORK


def load_records() -> list[dict]:
    recs = []
    for f in sorted(RECORDS.glob("*.jsonl")):
        recs += [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [e for e in recs if e.get("text")]


def objects_stage() -> list[dict]:
    from . import objects
    objs = objects.load()
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "objects.json").write_text(json.dumps(objs, ensure_ascii=False))
    print(f"objects: {len(objs)} ({sum(1 for o in objs if o['in_snapshot'])} with API records, {sum(1 for o in objs if o['tax'])} vases with a taxonomy)", flush=True)
    return objs


def load_objects() -> list[dict]:
    p = WORK / "objects.json"
    return json.loads(p.read_text()) if p.exists() else objects_stage()


def harvest_stage(only, limit, paa_dir, texts):
    from .sources import brummer, cdm, ia, jstor, perseus
    RECORDS.mkdir(parents=True, exist_ok=True)

    def save(name, recs):
        with open(RECORDS / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"  {name}: {len(recs)} records", flush=True)
    jobs = {"cdm": lambda: cdm.harvest(limit), "brummer": lambda: brummer.harvest(limit), "ia": lambda: ia.harvest(limit), "jstor": lambda: jstor.harvest(limit),
            "paa": lambda: perseus.paa(Path(paa_dir)) if paa_dir else None, "scaife": lambda: perseus.scaife([Path(t) for t in texts]) if texts else None}
    for name, job in jobs.items():
        if only and name not in only:
            continue
        print(f"{name}:", flush=True)
        try:
            recs = job()
        except Exception as e:
            print(f"  {name} failed: {e}", flush=True)
            continue
        if recs is None:
            continue
        if name == "ia":
            ia.full_text(recs)
        save(name, recs)


def match_stage(evaluate: bool, sample: int, judged_file: str | None):
    from . import evaluate as ev, match, objects, publish
    from .sources import editorial, met_links
    objs = load_objects()
    recs = load_records()
    snap = objects.snapshot()
    mrecs, mpairs = met_links.harvest(objs, snap)
    base = len(recs)
    recs += mrecs + editorial.harvest()
    mpairs = [(oi, base + k, kind) for oi, k, kind in mpairs]
    print(f"records: {len(recs)}", flush=True)
    ctx = match.build_context(objs, recs)
    rows = match.run(ctx, mpairs)
    publish.write(objs, recs, rows)
    if evaluate or sample or judged_file:
        auto = ev.automatic(ctx, rows) if evaluate else None
        n = ev.sample_sheet(rows, recs, {o["id"]: o for o in objs}, sample, PUBLISH / "review_sample.csv") if sample else None
        man = ev.judged(Path(judged_file)) if judged_file else None
        ev.write(auto, man, n)
        if auto:
            print(json.dumps(auto["by"].get("all", {}), indent=1), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(prog="paa_met_discovery", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["objects", "harvest", "images", "match", "evaluate", "run"])
    ap.add_argument("--only", nargs="*", default=None, help="sources to harvest")
    ap.add_argument("--limit", type=int, default=0, help="stop each source after about this many records")
    ap.add_argument("--paa", help="checkout of perseus-aa/perseus-aa.github.io")
    ap.add_argument("--texts", nargs="*", default=[], help="checkouts of PerseusDL canonical-greekLit and canonical-latinLit")
    ap.add_argument("--evaluate", action="store_true", help="evaluate after matching")
    ap.add_argument("--sample", type=int, default=0, help="write a review sheet of N candidates for a curator")
    ap.add_argument("--judged", help="a review sheet with judgements, to score")
    ap.add_argument("--image-hours", type=float, default=1.8)
    a = ap.parse_args()
    if a.stage in ("objects", "run"):
        objects_stage()
    if a.stage in ("harvest", "run"):
        harvest_stage(a.only, a.limit, a.paa, a.texts)
    if a.stage in ("images", "run"):
        from . import images
        images.run(load_objects(), load_records(), a.image_hours)
    if a.stage in ("match", "run"):
        match_stage(a.evaluate or a.stage == "run", a.sample, a.judged)
    if a.stage == "evaluate":
        match_stage(True, a.sample, a.judged)
