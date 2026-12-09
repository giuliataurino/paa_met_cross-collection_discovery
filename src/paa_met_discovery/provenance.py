"""Dealers' stock cards (the Brummer Gallery Records) matched to the department's objects by multimodal reasoning.

A card and an object are the same thing only if the evidence of different kinds agrees, so each candidate is judged
on independent kinds of evidence and the reasoning is written out:

  custody   the chain of ownership: the card's buyer and sale date against the Met's credit line and accession year
            ("sold to the Metropolitan Museum, 1947" and accessioned 1947; "sold to Walter C. Baker, 1937" and
            "Bequest of Walter C. Baker, 1971"; "Gift of Ernest Brummer, 1957" for stock never sold). Impossible chains
            rule a pair out: the Met cannot have accessioned the object before Brummer bought it.
  image     the card's photograph (cropped from the top left of the card, and the whole card) against the object's
            picture: CLIP likeness, scaled on how close a card's best objects usually are
  size      the card's measurement (inches or cm) against the object's largest dimension
  meaning   the card's description in the department's vector space; with vocabulary (AAT), names and the Beazley
            taxonomy for vases
Confidence is the weighted mean of the kinds present (config.PROV_WEIGHTS), and a candidate is kept only when at least
two independent kinds (custody, image, size, meaning) support it and what the object is agrees: the description
(meaning, vocabulary or taxonomy at 0.5 or more), or a close picture (0.6) with a description that does not contradict
(meaning 0.2). A description that contradicts (meaning below 0.15) rules the pair out. Exact: a publication that gives a card's stock
number next to the object's accession number, or a card that gives the Met's accession number.
"""
from __future__ import annotations

import re
from collections import defaultdict

import numpy as np

from .config import GENERIC, PROV_MIN_CONF, PROV_PER_CARD, PROV_PER_OBJ, PROV_WEIGHTS
from .identifiers import accession_hits, snippet
from .match import Context, confidence, decisive, group_scores
from .sources.common import read_ocr

STOP = {"inc", "co", "company", "galleries", "gallery", "museum", "art", "of", "the", "mrs", "mr", "dr", "and", "new",
        "york", "estate", "sale", "collection", "jr", "sr", "&", "ltd"}
INSTITUTION = re.compile(r"museum|gallery|galleries|institute|college|university|foundation|society|academy", re.I)
STOCK_NEAR = re.compile(r"Brummer\b[^.;]{0,120}?\b([NPX]\d{2,5}[a-z]{0,2})\b")


def years(s: str) -> list[int]:
    return [int(y) for y in re.findall(r"\b(1[89]\d\d|20[0-2]\d)\b", s or "")]


def credit_surnames(credit: str) -> set[str]:
    """Surnames in a credit line: the last word of each name ("Gift of Mrs. Frank Knox, 1953" -> knox;
    "Purchase, Walter C. Baker Gift, 1956" -> baker), not first names that happen to match a buyer's surname."""
    out = set()
    for m in re.finditer(r"([A-Z][A-Za-z'-]+)(?=\s*(?:,|;|$|\s+(?:Gift|Bequest|Fund|Collection|Foundation|and|in)\b))", credit or ""):
        w = m.group(1).lower()
        if w not in STOP and w not in {"gift", "bequest", "fund", "purchase", "rogers", "fletcher", "dodge", "anonymous"}:
            out.add(w)
    return out


def surnames(buyer: str) -> set[str]:
    out = set()
    for part in re.split(r";|\band\b|,", buyer or ""):
        ws = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]+", part) if w.lower() not in STOP and len(w) > 2]
        if ws:
            out.add(ws[-1].lower())
    return out


def custody(card: dict, o: dict) -> tuple[float | None, str, bool]:
    """(score or None when the chain says nothing, the reasoning, whether the pair is possible at all)."""
    x = card.get("extra", {})
    py = (years(x.get("purchase date", "")) or [None])[0]
    sys_ = years(x.get("sale date", ""))
    buyer = x.get("sold to", "")
    ay, credit = o.get("acc_year"), o.get("credit", "")
    acc = f"accessioned {ay}" if ay else "accession year unknown"
    if ay and py and ay < py:
        return None, f"impossible: the Met accessioned it in {ay}, before Brummer bought this in {py}", False
    if re.search(r"metropolitan", buyer, re.I):
        gift = re.match(r"\s*(?:gift|bequest|promised gift) of (?!.*brummer)([^,]+)", credit, re.I)
        if gift and ay and any(s <= ay <= s + 2 for s in sys_):
            return 0.3, f"sold to the Met in {', '.join(map(str, sys_))}, but the Met had this object from {gift.group(1).strip()} ({credit})", True
        if ay and any(s <= ay <= s + 2 for s in sys_):
            return 1.0, f"sold to the Met in {', '.join(map(str, sys_))}; {acc} ({credit or 'credit line not given'})", True
        if ay and sys_:
            return 0.15, f"sold to the Met in {', '.join(map(str, sys_))}, but this object was {acc}", True
        return None, "sold to the Met; the sale year or the accession year is missing", True
    if "brummer" in credit.lower():
        if not buyer or "brummer" in buyer.lower():
            return 0.9, f"never sold by the gallery; the Met's credit line: {credit}", True
        return 0.2, f"sold to {buyer}, yet the Met had it from the Brummers ({credit})", True
    names = surnames(buyer)
    hit = sorted(names & credit_surnames(credit))
    if hit and (not ay or not sys_ or ay >= min(sys_)):
        return 0.85, f"sold to {buyer} in {', '.join(map(str, sys_)) or '?'}; the Met's credit line: {credit}", True
    if buyer and ay and sys_ and ay < min(sys_):
        return 0.05, f"the Met accessioned it in {ay}, while Brummer still held this (sold to {buyer} in {min(sys_)})", True
    if buyer and INSTITUTION.search(buyer):
        return 0.1, f"sold to another institution: {buyer}", True
    return None, (f"sold to {buyer}; the Met's credit line ({credit or 'not given'}) does not name the buyer" if buyer
                  else "the card names no buyer"), True


def size_part(card: dict, o: dict) -> tuple[float | None, str]:
    a, b = card.get("size_cm"), o.get("size")
    if not a or not b:
        return None, ""
    r = min(a, b) / max(a, b)
    return float(np.clip((r - 0.6) / 0.35, 0, 1)), f"card {a:g} cm, object {b:g} cm ({r:.0%})"


class Pictures:
    """CLIP of each card (whole card and crops of its photograph) against the objects' pictures, scaled on how close a
    card's best objects usually are."""

    def __init__(self, c: Context, cards: list[int]):
        self.ok = bool(c.img) and len(c.img["MV"]) > 0
        self.sims, self.c = {}, c
        if not self.ok:
            return
        for ei in cards:
            key = f"brummer:{c.recs[ei]['id']}"
            rows = [c.img["erow"][k] for k in (key, key + "#tl", key + "#tl2") if k in c.img["erow"]]
            if rows:
                self.sims[ei] = (c.img["EV"][rows] @ c.img["MV"].T).max(0)
        if self.sims:
            allv = np.stack(list(self.sims.values()))
            self.lo = float(np.median(np.percentile(allv, 99, axis=1)))
            self.hi = float(np.percentile(allv.max(1), 99))
        else:
            self.ok = False

    def top(self, ei: int, k: int) -> list[int]:
        """Object ids of the k objects whose pictures are closest to the card's."""
        if ei not in self.sims:
            return []
        s = self.sims[ei]
        return [int(self.c.img["met_id"][a]) for a in np.argsort(-s)[:k]]

    def score(self, ei: int, oid: int) -> tuple[float | None, float | None]:
        a = self.c.img["mrow"].get(oid) if self.ok else None
        if a is None or ei not in self.sims:
            return None, None
        cos = float(self.sims[ei][a])
        return float(np.clip((cos - self.lo) / max(1e-6, self.hi - self.lo), 0, 1)), cos


def run(c: Context) -> list:
    objs, recs = c.objs, c.recs
    byid = {o["id"]: i for i, o in enumerate(objs)}
    cards = [ei for ei, e in enumerate(recs) if e["source"] == "brummer" and not e["id"].endswith("#exhibited")]
    if not cards:
        return []
    by_stock = {recs[ei]["locator"]: ei for ei in cards}
    pics = Pictures(c, cards)
    from .identifiers import accession_index
    acc = accession_index(objs)
    rows = []
    # ---- exact: a stock number next to the accession number in any text; a card giving the accession number
    exact = {}
    for ei, e in enumerate(recs):
        if e["source"] in ("brummer", "scaife", "met", "editorial"):
            continue
        for t in (e["text"], read_ocr(e) or ""):
            if "Brummer" not in t:
                continue
            for m in STOCK_NEAR.finditer(t):
                ci = by_stock.get(m.group(1))
                if ci is None:
                    continue
                seg = t[max(0, m.start() - 400):m.end() + 400]
                for oi, pos in accession_hits(seg, acc):
                    exact[(oi, ci)] = (7, snippet(seg, pos, 120), f"{e['title'][:80]}")
    for ci in cards:
        for oi, pos in accession_hits(recs[ci]["text"], acc):
            exact.setdefault((oi, ci), (2, snippet(recs[ci]["text"], pos), "the card"))
    for (oi, ci), (kind, passage, where) in exact.items():
        why = [f"{'stock number ' + recs[ci]['locator'] + ' given next to accession number ' + objs[oi]['acc'] if kind == 7 else 'the card gives the accession number ' + objs[oi]['acc']} ({where})"]
        cu, txt, _ok = custody(recs[ci], objs[oi])
        why.append(f"chain of custody: {txt}")
        rows.append([objs[oi]["id"], ci, 1.0, kind, {"custody": cu} if cu is not None else {}, None, [], passage, "identifier only", recs[ci]["locator"], why])
    # ---- scored
    credit_words = defaultdict(set)   # word of a credit line -> objects
    for i, o in enumerate(objs):
        for w in re.findall(r"[a-z][a-z'-]+", o.get("credit", "").lower()):
            credit_words[w].add(i)
    brummer_credit = credit_words.get("brummer", set())
    by_year = defaultdict(list)
    for i, o in enumerate(objs):
        if o.get("acc_year"):
            by_year[o["acc_year"]].append(i)
    scored = defaultdict(list)
    for ci in cards:
        card = recs[ci]
        x = card.get("extra", {})
        gs = group_scores(c, ci)
        top_groups = [g for g in np.argsort(-gs)[:40] if len(c.gmembers[g]) <= GENERIC][:25]
        cand = {oi for g in top_groups for oi in c.gmembers[g][:30]}
        cand |= {byid[i] for i in pics.top(ci, 15) if i in byid}
        buyer = x.get("sold to", "")
        if not buyer or "brummer" in buyer.lower():
            cand |= set(brummer_credit)
        names = surnames(buyer)
        if names and not re.search(r"metropolitan", buyer, re.I):
            for n in names:
                if len(credit_words.get(n, ())) <= 1500:   # a buyer's name, not a word every credit line has
                    cand |= credit_words.get(n, set())
        if re.search(r"metropolitan", buyer, re.I):
            pool = [i for s in years(x.get("sale date", "")) for y in (s, s + 1, s + 2) for i in by_year.get(y, [])]
            if pool:
                g_of = np.array([c.gid(i) for i in pool])
                order = np.argsort(-gs[g_of])[:40]
                cand |= {pool[k] for k in order}
                imgs = set(pics.top(ci, 400))
                cand |= {i for i in pool if objs[i]["id"] in imgs}
        for oi in cand:
            if (oi, ci) in exact:
                continue
            o = objs[oi]
            cu, ctext, possible = custody(card, o)
            if not possible:
                continue
            p, shared, _d = c.parts(oi, ci)
            p.pop("text", None)
            im, cos = pics.score(ci, o["id"])
            p["image"] = im
            if im is None:
                p.pop("image")
            if cu is not None:
                p["custody"] = cu
            sz, stext = size_part(card, o)
            if sz is not None:
                p["size"] = sz
            strong = [k for k in ("custody", "image", "size", "meaning") if (p.get(k) or 0) >= 0.5]
            # what the object is must agree too: the picture or the description, not only the paperwork and the size
            # a card scan is mostly typed text, so the picture alone cannot say what the object is: the description
            # must agree (meaning, vocabulary or taxonomy), or the picture must be close and the description not contradict
            mean = p.get("meaning") or 0
            content = (max(mean, p.get("vocab") or 0, p.get("taxonomy") or 0) >= 0.5
                       or ((p.get("image") or 0) >= 0.6 and mean >= 0.2))
            conf = confidence(p, PROV_WEIGHTS)
            if conf < PROV_MIN_CONF or len(strong) < 2 or not content or mean < 0.15:
                continue
            why = [f"chain of custody: {ctext}"]
            if im is not None:
                why.append(f"picture: card photograph against the object's, CLIP {cos:.2f} (scaled {im:.2f})")
            else:
                why.append("picture: none to compare")
            if stext:
                why.append(f"size: {stext}")
            why.append(f"description: meaning {p['meaning']:.2f}" + (f", vocabulary {p['vocab']:.2f}" if "vocab" in p else "")
                       + (f", taxonomy {p['taxonomy']:.2f}" if "taxonomy" in p else "") + (f", names {', '.join(shared)}" if shared else ""))
            why.append("supported by " + ", ".join(strong))
            scored[ci].append([o["id"], ci, round(conf, 3), 0, {k: round(v, 3) for k, v in p.items()}, None, shared, "",
                               decisive(p, PROV_WEIGHTS), card["locator"], why])
    per_obj = defaultdict(list)
    for ci, lst in scored.items():
        lst.sort(key=lambda r: -r[2])
        if len(lst) > 1 and lst[0][2] - lst[1][2] < 0.03:
            for r in lst[:2]:
                r[10].append(f"ambiguous: another object scores within {lst[0][2] - lst[1][2]:.2f}")
        for r in lst[:PROV_PER_CARD]:
            per_obj[r[0]].append(r)
    for oid, lst in per_obj.items():
        rows += sorted(lst, key=lambda r: -r[2])[:PROV_PER_OBJ]
    # ---- exhibitions noted on a matched card become part of the object's exhibition history
    out = list(rows)
    for r in rows:
        card = recs[r[1]]
        note = card.get("extra", {}).get("exhibited")
        if not note:
            continue
        key = card["id"] + "#exhibited"
        ei = next((i for i in range(len(recs) - 1, -1, -1) if recs[i]["id"] == key), None)
        if ei is None:
            recs.append({"source": "brummer", "id": key, "title": f"{note} (Brummer card {card['locator']})", "text": note,
                         "date": "", "url": card["url"], "collection": "The Brummer Gallery Records", "type": "exhibition history",
                         "work": "Brummer", "locator": card["locator"], "image": "",
                         "extra": {"exhibition": note, "recorded on": f"Brummer card {card['locator']}"}})
            ei = len(recs) - 1
        out.append([r[0], ei, r[2], r[3], {}, None, [], note, "via the card", card["locator"],
                    [f"noted on Brummer card {card['locator']}, which matches this object" + (" exactly" if r[3] else f" with confidence {r[2]:.2f}")]])
    n_ex = sum(1 for r in rows if r[3])
    print(f"provenance: {len(cards)} cards; {n_ex} exact, {len(rows) - n_ex} scored card-object pairs; "
          f"{len(out) - len(rows)} exhibitions from the cards", flush=True)
    return out
