"""Stage 4: match records to objects. Exact matches first, then scored candidates.

Exact (no score; listed first, with what was found and where):
  1 object ID                 the record is the Internet Archive's copy of the object's own Met record
  2 accession in metadata     the record's title, description, subjects or catalogue number give the accession number
  3 accession in full text    the OCR text of a catalogue, Bulletin or sale catalogue gives it (with the passage)
  4 the Met's own link        Wikidata item of the object; AAT and Wikidata concepts of its tags
  5 editorial citation        a Beazley list (ABV, ARV2, Paralipomena, Addenda), a BAPD number or a CVA plate, cited in
                              a record already linked exactly to the object, or next to its accession number in full text
  6 identifier via Wikidata   a Beazley Archive number that Wikidata records for the object

Scored (confidence = weighted mean of the parts the pair has; weights in config.WEIGHTS):
  meaning    closeness in the department's faceted vector space: the record against the object's description and
             against each facet (what, subject, material, culture, period, maker), scaled by how unusually close it is
  names      rare names both use (painters, sites, collectors, figures)
  vocab      Getty AAT concepts of the object that the record also names
  taxonomy   for vases: agreement of fabric, technique, shape and painter, conflicts counted against
  text       the best passage of the record's OCR text for the object
  image      1 for the same photograph (perceptual hash), otherwise CLIP likeness
Literary passages (Scaife) use the figures both name and closeness in meaning (config.LIT_WEIGHTS). A vase fits the
scope of a Met CVA fascicule: a taxonomy-only candidate. Every row carries a counterfactual check.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np

from . import taxonomy, vocab
from .config import (FACET_WEIGHTS, GENERIC, IMG_FIND, LIT_PER_OBJ, LIT_SHORTLIST, LIT_WEIGHTS, MAX_EXACT, MIN_CONF, MODEL, PER_OBJ,
                     RETRIEVE_K, SAME_PHOTO, WEIGHTS, WORK)
from .identifiers import IA_MET_ID, accession_hits, accession_index, snippet
from .sources.common import read_ocr

SCORED = ("cdm", "ia", "jstor", "paa")   # sources matched by evidence (Scaife has its own rule; Met links and editorial records are exact or scope)
STOP = set("""a an and are as at be by for from in into is it its of on or the to with without his her their this that these those
one two three four five six part parts probably possibly perhaps ca about early late mid middle century centuries half quarter
third bce b.c a.d ad fragment fragments object objects museum metropolitan art new york collection department greek roman
period ware made various unknown""".split())


def words(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-zà-ÿ][a-zà-ÿ'-]{2,}", (t or "").lower()) if w not in STOP}


@dataclass
class Context:
    objs: list
    recs: list
    groups: dict = field(default_factory=dict)
    gtexts: list = field(default_factory=list)
    gidx: dict = field(default_factory=dict)
    gmembers: list = field(default_factory=list)
    G: np.ndarray = None           # object descriptions, one row per distinct description
    F: dict = field(default_factory=dict)  # facet vectors per distinct description
    R: np.ndarray = None           # record embeddings
    rare: dict = field(default_factory=dict)
    owords: list = field(default_factory=list)
    rwords: list = field(default_factory=list)
    rvocab: list = field(default_factory=list)
    rtax: list = field(default_factory=list)
    lo: float = 0.5
    hi: float = 0.9
    img: dict = field(default_factory=dict)
    enc: object = None             # the encoder, for passages embedded on demand

    def gid(self, oi: int) -> int:
        return self.gidx[self.objs[oi]["text"].lower()]

    def meaning(self, oi: int, ei: int) -> float:
        g = self.gid(oi)
        r = self.R[ei]
        desc = float(self.G[g] @ r)
        fw = [(w, float(self.F[f][g] @ r)) for f, w in FACET_WEIGHTS.items() if self.F[f][g].any()]
        fac = sum(w * c for w, c in fw) / sum(w for w, _ in fw) if fw else desc
        cos = 0.5 * desc + 0.5 * fac
        return float(np.clip((cos - self.lo) / max(1e-6, self.hi - self.lo), 0, 1))

    def names(self, oi: int, ei: int) -> tuple[float, list[str]]:
        shared = self.rwords[ei] & self.owords[oi]
        return min(1.0, sum(self.rare[w] for w in shared) / 14), sorted(shared, key=lambda w: -self.rare[w])[:6]

    def image(self, oi: int, ei: int):
        if not self.img:
            return None, None
        a, b = self.img["mrow"].get(self.objs[oi]["id"]), self.img["erow"].get(f"{self.recs[ei]['source']}:{self.recs[ei]['id']}")
        if a is None or b is None:
            return None, None
        d = bin((int(self.img["MH"][a]) ^ int(self.img["EH"][b])) & ((1 << 64) - 1)).count("1")
        return (1.0 if d <= SAME_PHOTO else max(0.0, float(self.img["MV"][a] @ self.img["EV"][b]))), d

    def parts(self, oi: int, ei: int, ocr_part=None) -> tuple[dict, list, int | None]:
        o = self.objs[oi]
        p = {"meaning": self.meaning(oi, ei)}
        p["names"], shared = self.names(oi, ei)
        v = vocab.overlap(set(o["vocab"]), self.rvocab[ei])
        if v is not None:
            p["vocab"] = v
        if o["tax"]:
            t = taxonomy.agreement(o["tax"], self.rtax[ei])
            if t is not None:
                p["taxonomy"] = t
        if ocr_part is not None:
            p["text"] = ocr_part
        im, d = self.image(oi, ei)
        if im is not None:
            p["image"] = im
        if len(self.groups[o["text"].lower()]) > GENERIC:
            p["meaning"] = min(p["meaning"], 0.3)  # a description shared by many objects says little about this one
        return p, shared, d


def confidence(parts: dict, weights=WEIGHTS) -> float:
    use = {k: v for k, v in parts.items() if k in weights and v is not None}
    return sum(weights[k] * v for k, v in use.items()) / sum(weights[k] for k in use) if use else 0.0


def decisive(parts: dict, weights=WEIGHTS) -> list[str]:
    """Counterfactual: the parts without which the confidence would fall below the threshold."""
    out = []
    for k in parts:
        rest = {j: v for j, v in parts.items() if j != k}
        if confidence(rest, weights) < MIN_CONF:
            out.append(k)
    return out


def encoder():
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(MODEL)
    return lambda xs: m.encode(xs, batch_size=128, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True).astype(np.float32)


def group_scores(c: Context, ei: int) -> np.ndarray:
    """meaning()'s blended cosine of record ei with every distinct object description, before scaling."""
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


def build_context(objs: list[dict], recs: list[dict], enc=None) -> Context:
    enc = enc or encoder()
    c = Context(objs, recs)
    for i, o in enumerate(objs):
        c.groups.setdefault(o["text"].lower(), []).append(i)
    c.gtexts = list(c.groups)
    c.gidx = {t: g for g, t in enumerate(c.gtexts)}
    c.gmembers = [c.groups[t] for t in c.gtexts]
    c.G = enc(c.gtexts)
    first = [objs[m[0]] for m in c.gmembers]
    for f in FACET_WEIGHTS:
        vals = [o["facets"][f] for o in first]
        uniq = sorted({v for v in vals if v})
        emb = dict(zip(uniq, enc(uniq))) if uniq else {}
        c.F[f] = np.stack([emb[v] if v else np.zeros(c.G.shape[1], np.float32) for v in vals])
    # Scaife passages (tens of thousands, long) are embedded later and only when they name an object's figures
    c.enc = enc
    need = [i for i, e in enumerate(recs) if e["source"] != "scaife"]
    c.R = np.zeros((len(recs), c.G.shape[1]), np.float32)
    if need:
        c.R[need] = enc([recs[i]["text"][:1000] for i in need])
    print(f"embedded {len(c.gtexts)} distinct object descriptions, their facets, and {len(need)} records with {MODEL}", flush=True)
    df = Counter(w for o in objs for w in words(o["text"]))
    c.rare = {w: math.log(len(objs) / n) for w, n in df.items() if n <= 60}
    c.owords = [words(o["text"]) & c.rare.keys() for o in objs]
    c.rwords = [words(e["text"]) & c.rare.keys() for e in recs]
    c.rvocab = [vocab.of_text(e["text"]) for e in recs]
    c.rtax = [taxonomy.from_text(e["text"]) for e in recs]
    # how unusually close: the spread of each scored record's best cosine sets the 0..1 scale of the meaning part
    sc = [i for i, e in enumerate(recs) if e["source"] in SCORED]
    # on the same blend of description and facet cosines that meaning() uses: 0 at the level of the top tenth of
    # objects for a typical record (closer than most unrelated objects), 1 at the 99th percentile of best matches
    if sc:
        rng = np.random.default_rng(0)
        pick = sc if len(sc) <= 600 else sorted(rng.choice(sc, 600, replace=False).tolist())
        bl = np.stack([group_scores(c, ei) for ei in pick])
        c.lo = float(np.median(np.percentile(bl, 90, axis=1)))
        c.hi = float(np.percentile(bl.max(1), 99))
    print(f"meaning scale: blended cosine {c.lo:.3f} -> 0, {c.hi:.3f} -> 1", flush=True)
    npz = WORK / "images.npz"
    if npz.exists():
        z = np.load(npz, allow_pickle=False)
        c.img = {"mrow": {int(k): i for i, k in enumerate(z["met_id"])}, "erow": {str(k): i for i, k in enumerate(z["ext_key"])},
                 "MV": z["met_clip"].astype(np.float32), "EV": z["ext_clip"].astype(np.float32), "MH": z["met_phash"], "EH": z["ext_phash"],
                 "met_id": z["met_id"], "ext_key": z["ext_key"]}
    return c


def run(c: Context, met_pairs: list[tuple[int, int, int]]):
    objs, recs = c.objs, c.recs
    byid = {o["id"]: i for i, o in enumerate(objs)}
    acc = accession_index(objs)
    work_rec = {e["work"]: i for i, e in enumerate(recs) if e["source"] == "editorial" and e.get("work") and not e.get("locator")}
    exact: dict[tuple, list] = {}   # (oi, ei) -> [kind, passage, locator]

    def add_exact(oi, ei, kind, passage="", locator=""):
        if (oi, ei) not in exact or exact[(oi, ei)][0] > kind:
            exact[(oi, ei)] = [kind, passage, locator]

    def cite(oi, text, around=None):
        """Editorial citations in a text about object oi (near position `around` when given)."""
        seg = text if around is None else text[max(0, around - 400):around + 400]
        for work, loc, pos in taxonomy.citations(seg):
            ei = work_rec.get(work)
            if ei is not None:
                add_exact(oi, ei, 5, snippet(seg, pos, 90), loc)
    # ---- exact: object ID, accession in metadata, the Met's own links
    for ei, e in enumerate(recs):
        m = IA_MET_ID.fullmatch(e["id"]) if e["source"] == "ia" else None
        if m and int(m.group(1)) in byid:
            add_exact(byid[int(m.group(1))], ei, 1)
        if e["source"] in SCORED:
            if e.get("accession"):
                for oi in acc.get(e["accession"].lower(), []):
                    add_exact(oi, ei, 2, f"Catalogue number {e['accession']}")
            for oi, pos in accession_hits(e["text"], acc):
                add_exact(oi, ei, 2, snippet(e["text"], pos))
    for oi, ei, kind in met_pairs:
        add_exact(oi, ei, kind, "", recs[ei].get("locator", ""))
    # citations inside records already linked exactly (a Perseus entry's bibliography, a Met record's text)
    for (oi, ei), (kind, *_r) in list(exact.items()):
        if kind in (1, 2):
            e = recs[ei]
            cite(oi, " ".join([e["text"]] + list((e.get("extra") or {}).values())))
    print(f"exact: {Counter(v[0] for v in exact.values())}", flush=True)
    # ---- scored: first stage (meaning), then pictures
    copies = {ei for (oi, ei), v in exact.items() if v[0] == 1}
    cand = set()
    sc = [i for i, e in enumerate(recs) if e["source"] in SCORED and i not in copies]
    for s in range(0, len(sc), 512):
        idx = sc[s:s + 512]
        S = c.R[idx] @ c.G.T
        top = np.argpartition(-S, min(RETRIEVE_K, S.shape[1] - 1), axis=1)[:, :RETRIEVE_K]
        for r, ei in enumerate(idx):
            n = 0
            for g in sorted(top[r], key=lambda g: -S[r, g]):
                if S[r, g] < c.lo or n >= 8:
                    break
                if len(c.gmembers[g]) > GENERIC:
                    continue
                for oi in c.gmembers[g][:30]:
                    cand.add((oi, ei))
                n += 1
    if c.img and len(c.img["EV"]) and len(c.img["MV"]):
        ekey = {f"{e['source']}:{e['id']}": i for i, e in enumerate(recs)}
        for s in range(0, len(c.img["EV"]), 1024):
            Sim = c.img["EV"][s:s + 1024] @ c.img["MV"].T
            for r, row in enumerate(Sim):
                ei = ekey.get(str(c.img["ext_key"][s + r]))
                if ei is None:
                    continue
                for a in np.argsort(-row)[:3]:
                    same = bin((int(c.img["MH"][a]) ^ int(c.img["EH"][s + r])) & ((1 << 64) - 1)).count("1") <= SAME_PHOTO
                    if row[a] < IMG_FIND and not same:
                        break
                    oi = byid.get(int(c.img["met_id"][a]))
                    if oi is not None:
                        cand.add((oi, ei))
    print(f"scored candidates to assess: {len(cand)}", flush=True)
    # ---- full text: accession numbers (exact), citations near them (editorial), best passage per candidate
    by_ext = defaultdict(list)
    for oi, ei in cand:
        by_ext[ei].append(oi)
    ocr_part = {}
    for ei, e in enumerate(recs):
        t = read_ocr(e)
        if not t:
            continue
        for oi, pos in accession_hits(t, acc):
            add_exact(oi, ei, 3, snippet(t, pos))
            cite(oi, t, pos)
        if by_ext.get(ei):
            toks = t.split()
            chunks = [" ".join(toks[k:k + 140]) for k in range(0, len(toks), 100)]
            cw = [words(x) for x in chunks]
            for oi in by_ext[ei]:
                title = objs[oi]["title"].lower()
                best, bk = 0.0, -1
                for k, ws in enumerate(cw):
                    s = min(1.0, sum(c.rare[w] for w in ws & c.owords[oi]) / 20)
                    if len(title.split()) >= 3 and title in chunks[k].lower():
                        s = min(1.0, s + 0.4)
                    if s > best:
                        best, bk = s, k
                ocr_part[(oi, ei)] = (round(best, 3), chunks[bk][:260] + "…" if bk >= 0 and best > 0 else "")
    rows = []
    for (oi, ei), (kind, passage, loc) in exact.items():
        cf = ""
        if kind in (1, 2, 3) and recs[ei]["source"] in SCORED:
            p, _, _ = c.parts(oi, ei, ocr_part.get((oi, ei), (None,))[0])
            cf = "found" if confidence(p) >= MIN_CONF else "identifier only"
            p = {k: round(v, 3) for k, v in p.items()}
        else:
            p = {}
        rows.append([objs[oi]["id"], ei, 1.0, kind, p, None, [], passage, cf, loc])
    for oi, ei in cand:
        if (oi, ei) in exact:
            continue
        o_part, passage = ocr_part.get((oi, ei), (None, ""))
        p, shared, d = c.parts(oi, ei, o_part if recs[ei].get("ocr") else None)
        conf = confidence(p)
        if conf < MIN_CONF:
            continue
        rows.append([objs[oi]["id"], ei, round(conf, 3), 0, {k: round(v, 3) for k, v in p.items()}, d, shared, passage, decisive(p), ""])
    # ---- CVA scope: vases that fit a Met fascicule (taxonomy-only candidates)
    for oi, o in enumerate(objs):
        for met, fit in taxonomy.cva_scope_fit(o["tax"], o["period"], o["acc"]) if o["tax"] else []:
            ei = work_rec.get(f"CVA{met}")
            if ei is not None and (oi, ei) not in exact:
                y = taxonomy.accession_year(o["acc"])
                note = f"in the scope of Met fascicule {met}" + (f"; accessioned {y}, before it was published" if y else "")
                rows.append([o["id"], ei, round(fit, 3), 0, {"taxonomy": round(fit, 3)}, None, [], "", ["taxonomy"], note])
    rows += literary(c)
    from . import provenance
    rows += provenance.run(c)
    return select(rows, recs)


def literary(c: Context) -> list:
    """Passages that name the figures an object shows, scored by the figures both name (weighted by rarity in the
    texts) and the passage's closeness in meaning to the object's description."""
    from .sources.perseus import norm
    from .config import RECORDS
    import json
    nf = RECORDS / "names.json"
    if not nf.exists():
        return []
    nj = json.loads(nf.read_text())
    total, figs = nj["passages"], nj["names"]
    idf = {n: math.log(total / max(1, v["passages"])) for n, v in figs.items()}
    inv = defaultdict(list)
    for ei, e in enumerate(c.recs):
        if e["source"] == "scaife":
            for n in e.get("names", []):
                inv[n].append(ei)
    # first by the figures named: per object, the LIT_SHORTLIST passages that share the most (rarity-weighted) of
    # its figures, preferring passages about fewer other figures; only these are embedded and scored for meaning
    short = []
    for g, mem in enumerate(c.gmembers):
        o = c.objs[mem[0]]
        own = {norm(w) for w in re.findall(r"[A-Z][a-z]{2,}", o["title"] + " " + " ".join(o["tags"]))} & figs.keys()
        cand = {ei for n in own for ei in inv[n]}
        if not cand:
            continue
        tot = sum(idf[n] for n in own)
        ranked = sorted(((sum(idf[n] for n in own & set(c.recs[ei]["names"])) / tot, -len(c.recs[ei]["names"]), ei) for ei in cand), reverse=True)
        short.append((g, own, [(ns, ei) for ns, _, ei in ranked[:LIT_SHORTLIST]]))
    todo = sorted({ei for _, _, lst in short for _, ei in lst})
    if todo:
        c.R[todo] = c.enc([c.recs[ei]["text"][:600] for ei in todo])
    print(f"literary: {len(todo)} of {len({e for v in inv.values() for e in v})} passages shortlisted and embedded", flush=True)
    scored, per_passage = [], Counter()
    for g, own, lst in short:
        cand = [ei for _, ei in lst]
        sims = c.R[cand] @ c.G[g]
        for k, (ns, ei) in enumerate(lst):
            scored.append((g, ei, ns, float(sims[k]), sorted(own & set(c.recs[ei]["names"]))))
    if not scored:
        return []
    lo, hi = np.percentile([s[3] for s in scored], [50, 99])
    best = defaultdict(list)
    for g, ei, nscore, cos, shared in scored:
        p = {"names": round(nscore, 3), "meaning": round(float(np.clip((cos - lo) / max(1e-6, hi - lo), 0, 1)), 3)}
        best[g].append((confidence(p, LIT_WEIGHTS), ei, p, shared))
    rows = []
    for g, lst in best.items():
        for conf, ei, p, shared in sorted(lst, key=lambda x: -x[0])[:LIT_PER_OBJ]:
            if conf < MIN_CONF or per_passage[ei] >= 30:
                continue
            for oi in c.gmembers[g][:30 - per_passage[ei]]:
                rows.append([c.objs[oi]["id"], ei, round(conf, 3), 0, p, None, shared, c.recs[ei]["text"][:300] + "…", decisive(p, LIT_WEIGHTS), ""])
            per_passage[ei] += len(c.gmembers[g])
    print(f"literary candidates: {len(rows)}", flush=True)
    return rows


def select(rows: list, recs: list) -> list:
    """Every exact match (up to MAX_EXACT an object), then the most confident others by kind of record."""
    per = defaultdict(list)
    for r in rows:
        per[r[0]].append(r)
    kept = []
    for lst in per.values():
        kept += sorted((r for r in lst if r[3]), key=lambda r: r[3])[:MAX_EXACT]
        scored = [r for r in lst if not r[3]]
        kept += sorted((r for r in scored if recs[r[1]]["source"] in SCORED), key=lambda r: -r[2])[:PER_OBJ]
        kept += sorted((r for r in scored if recs[r[1]]["source"] == "scaife"), key=lambda r: -r[2])[:LIT_PER_OBJ]
        kept += sorted((r for r in scored if recs[r[1]]["source"] == "editorial"), key=lambda r: -r[2])[:2]
        kept += [r for r in scored if recs[r[1]]["source"] == "brummer"]   # already limited per card and per object
    return kept
