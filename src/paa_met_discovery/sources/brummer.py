"""The Brummer Gallery Records (CONTENTdm collection p16028coll9, The Met Cloisters Library and Archives).

Over 14,000 stock cards of Joseph, Imre and Ernest Brummer's gallery (New York, 1914-1947): N numbers for New York
stock, P for stock shipped from Paris, X for consignments. Each card appears in OAI as three records: the recto scan,
the verso scan, and the described card ("N4003 : Head of a smiling child in Pentelic marble ... Greek. 4th C. B.C.",
with purchase and sale dates and associated cards). The card's IIIF manifest adds what OAI leaves out: Purchased From,
Sold To, prices, and the gallery's own classification ("Greek and Roman marbles and stones").

Only Greek, Roman, Etruscan, Cypriot and other classical cards are kept. The recto scan carries the object's photograph
(top left), used for image matching; exhibitions noted on a card ("Exhibited Los Angeles Museum, Mar. 1940") are
kept as the object's exhibition history.
"""
from __future__ import annotations

import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from ..config import CDMCACHE
from .common import S, UA, clean, get

CDM = "https://libmma.contentdm.oclc.org"
ALIAS = "p16028coll9"
NS = {"o": "http://www.openarchives.org/OAI/2.0/", "dc": "http://purl.org/dc/elements/1.1/"}
STOCK = r"[NPX]\d{1,5}[a-z]{0,3}"
CLASSICAL = re.compile(r"\b(greek|graeco|greco|roman|etruscan|italic|villanovan|cypriote?|cyprus|hellenistic|attic|"
                       r"corinthian|boeotian|laconian|tanagra|myrina|mycenaean|minoan|cycladic|archaic|classical|"
                       r"pompeii?an|campanian|apulian|lucanian|faliscan|kylix|amphora|krater|lekythos|hydria|oinochoe|"
                       r"skyphos|aryballos|alabastron|kantharos|pyxis|strigil|fibula|intaglio)\b", re.I)
NOT_CLASSICAL = re.compile(r"\b(gothic|romanesque|renaissance|byzantine|chinese|japanese|persian|islamic|egyptian|"
                           r"mexican|aztec|maya|peruvian|african|indian|french|spanish|italian 1[2-9]th)\b", re.I)
CULTURE = re.compile(r"\b(greek|graeco|greco|roman|etruscan|italic|villanovan|cypriote?|cyprus|hellenistic|attic|"
                     r"corinthian|boeotian|laconian|tanagra|myrina|mycenaean|minoan|cycladic|pompeii?an|campanian|"
                     r"apulian|lucanian|faliscan)\b", re.I)
CLASS_OK = re.compile(r"greek|roman|etrusc|classical|antique|ancient", re.I)
EXHIBITED = re.compile(r"\b(?:exhibited|exhibition|lent to|loaned to|on loan)\b[^;]*", re.I)
IN, CM = r"(\d+(?:\.\d+)?(?:\s+\d/\d+)?|\d/\d+)", None


def _num(t: str) -> float:
    t = t.strip()
    whole, _, frac = t.partition(" ")
    if "/" in whole:
        a, b = whole.split("/")
        return int(a) / int(b)
    v = float(whole)
    if frac and "/" in frac:
        a, b = frac.split("/")
        v += int(a) / int(b)
    return v


def size_cm(text: str) -> float | None:
    """The largest dimension a card gives: 'Height 8 1/2 in.', 'H. 21 cm', '12 inches high'."""
    vals = []
    for m in re.finditer(IN + r"\s*(?:in\b\.?|inch(?:es)?\b|\")", text, re.I):
        vals.append(_num(m.group(1)) * 2.54)
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(cm|mm)\b", text, re.I):
        vals.append(float(m.group(1)) / (10 if m.group(2).lower() == "mm" else 1))
    vals = [v for v in vals if 0.3 < v < 500]
    return round(max(vals), 1) if vals else None


def _manifest(ptr: str) -> dict:
    """Fields of a card's IIIF manifest (cached: the cards do not change)."""
    f = CDMCACHE / "brummer" / f"{ptr}.json"
    if f.exists():
        return json.loads(f.read_text())
    out = {}
    for k in range(3):
        try:
            r = S.get(f"{CDM}/iiif/{ALIAS}:{ptr}/manifest.json", headers=UA, timeout=60)
            if r.status_code == 404:
                break
            r.raise_for_status()
            for m in r.json().get("metadata") or []:
                lab, val = clean(m.get("label")), clean(m.get("value"))
                if lab and val:
                    out[lab] = val
            break
        except Exception as e:
            if k == 2:
                print(f"    manifest {ptr}: {e}", file=sys.stderr)
                return {}
            time.sleep(2 ** k)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out))
    return out


def harvest(limit: int = 0, budget_min: float = 45) -> list[dict]:
    t0 = time.time()
    scans, cards, rectos, pages = {}, [], set(), 0
    params = {"verb": "ListRecords", "metadataPrefix": "oai_dc", "set": ALIAS}
    while params:
        root = ET.fromstring(get(CDM + "/oai/oai.php", params, pause=0.2).content)
        for rec in root.iterfind(".//o:record", NS):
            ident = rec.findtext("o:header/o:identifier", "", NS)
            m = re.search(r"/(\d+)$", ident)
            md = rec.find(".//o:metadata", NS)
            if not m or md is None:
                continue
            ptr = m.group(1)
            vals = lambda k: [clean(e.text) for e in md.iter("{%s}%s" % (NS["dc"], k)) if e.text and clean(e.text)]
            title = (vals("title") or [""])[0]
            sm = re.fullmatch(rf"({STOCK})_(recto|verso)", title)
            if sm:
                scans[(sm.group(1), sm.group(2))] = ptr
                continue
            if re.search(r"[_ ]recto$", title, re.I):   # scans named otherwise (P and X cards)
                rectos.add(int(ptr))
                continue
            if re.search(r"[_ ]verso$", title, re.I):
                continue
            cm = re.match(rf"({STOCK})\s*:\s*(.*)", title, re.S)
            if not cm:
                continue
            desc = "; ".join(d for d in vals("description") if not re.fullmatch(r"Object inventory card number \S+", d))
            desc = re.sub(r"^Object inventory card number \S+;\s*", "", desc)
            dates = vals("date")
            rel = [r for r in vals("relation") if r != "The Brummer Gallery Records"]
            cards.append({"stock": cm.group(1), "ptr": ptr, "what": cm.group(2).strip(), "desc": desc,
                          "purchase_date": dates[0] if dates else "", "sale_date": dates[1] if len(dates) > 1 else "",
                          "associated": "; ".join(rel)})
        tok = root.findtext(".//o:resumptionToken", "", NS)
        params = {"verb": "ListRecords", "resumptionToken": tok} if tok else None
        pages += 1
        if pages % 25 == 0:
            print(f"    Brummer OAI: {len(cards)} cards, {len(scans)} scans, {time.time() - t0:.0f} s", flush=True)
        if time.time() - t0 > budget_min * 60 / 2:
            print("    Brummer OAI: half the time budget used; stopping the listing here", flush=True)
            break
    keep = [c for c in cards if CLASSICAL.search(c["what"] + " " + c["desc"]) and not NOT_CLASSICAL.search(c["what"])]
    if limit:
        keep = keep[:limit]
    print(f"  Brummer: {len(cards)} cards, {len(keep)} classical by their description; reading their manifests", flush=True)
    with ThreadPoolExecutor(4) as pool:
        mans = list(pool.map(lambda c: _manifest(c["ptr"]), keep))
    recs = []
    for c, man in zip(keep, mans):
        cls = man.get("Brummer Classification", "")
        if cls and not CLASS_OK.search(cls) and not CULTURE.search(c["what"]):
            continue   # the gallery's own classification ("Sassanian", "Gothic ...") overrules an object word ("fibula")
        recto = scans.get((c["stock"], "recto"))
        if recto is None:   # the card's scans come just before it: recto, verso, card
            p = int(c["ptr"])
            recto = next((str(q) for q in (p - 2, p - 1, p + 1) if q in rectos), None)
        text = f"{c['what']}. {c['desc']}".strip(". ")
        exhibited = [clean(m.group(0)) for m in EXHIBITED.finditer(c["desc"] + "; " + man.get("Notes", ""))]
        extra = {"stock number": c["stock"], "classification": cls, "purchased from": man.get("Purchased From", ""),
                 "purchase date": man.get("Object Purchase Date", c["purchase_date"]), "purchase price": man.get("Purchase Price", ""),
                 "sold to": man.get("Sold To", ""), "sale date": man.get("Object Sale Date", c["sale_date"]),
                 "sale price": man.get("Sale Price", ""), "associated cards": man.get("Associated Cards", c["associated"]),
                 "exhibited": "; ".join(exhibited)}
        recs.append({"source": "brummer", "id": f"{ALIAS}/{c['ptr']}", "title": f"Brummer {c['stock']}: {c['what'][:160]}",
                     "text": text, "date": extra["purchase date"], "url": f"{CDM}/digital/collection/{ALIAS}/id/{c['ptr']}",
                     "collection": "The Brummer Gallery Records", "type": "provenance", "work": "Brummer", "locator": c["stock"],
                     "size_cm": size_cm(text),
                     "image": f"{CDM}/iiif/2/{ALIAS}:{recto}/full/600,/0/default.jpg" if recto else "",
                     "extra": {k: v for k, v in extra.items() if v}})
    print(f"  Brummer: {len(recs)} classical cards ({sum(1 for r in recs if r['image'])} with the card's photograph, "
          f"{sum(1 for r in recs if 'sold to' in r['extra'])} with a buyer, {sum(1 for r in recs if 'exhibited' in r['extra'])} noting exhibitions), "
          f"{time.time() - t0:.0f} s", flush=True)
    return recs
