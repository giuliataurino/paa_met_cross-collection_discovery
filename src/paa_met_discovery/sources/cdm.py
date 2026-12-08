"""The Met's Thomas J. Watson Library Digital Collections on CONTENTdm (libmma.contentdm.oclc.org).

Its web services, site search and thumbnails sit behind a Cloudflare check; OAI-PMH is open, so records come
through it (Dublin Core: titles, descriptions, subjects), with the collection names from ListSets. Photographs and
archive records are factual; publications are art historical.
"""
from __future__ import annotations

import re
import sys
import time
import urllib.parse

import requests

from .common import S, TERMS, UA, clean, get, save_ocr

CDM = "https://libmma.contentdm.oclc.org"
BROWSER = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
           "Accept": "application/json, text/xml, text/plain, */*", "Accept-Language": "en-US,en;q=0.9"}


PICTURE = re.compile(r"photograph|image|picture|negative|lantern slide|glass plate|print|jpe?g|jp2|png|tiff?", re.I)


def cdm_rec(alias: str, ptr, title: str, text: str, date: str, coll: str, kind: str = "") -> dict:
    """kind: the record's type, format or file type; pictures get a thumbnail for image matching."""
    factual = re.search(r"photo|image|negative|slide|archiv|record|registrar|lantern|picture", (coll + " " + (title or "")).lower())
    r = {"source": "cdm", "id": f"{alias}/{ptr}", "title": title or "(untitled)", "text": text, "date": date,
         "url": f"{CDM}/digital/collection/{alias}/id/{ptr}", "collection": coll, "type": "factual" if factual else "art historical"}
    if PICTURE.search(kind or ""):
        r["image"] = f"{CDM}/digital/api/singleitem/collection/{alias}/id/{ptr}/thumbnail"
    return r


def cdm_probe() -> str:
    """CONTENTdm sites differ in which public interface they leave open; try each and log the answers."""
    tries = [("webservices", CDM + "/digital/bl/dmwebservices/index.php?q=dmGetCollectionList/json"),
             ("site-api", CDM + "/digital/api/search/searchterm/greek/maxRecords/5"),
             ("oai", CDM + "/oai/oai.php?verb=Identify")]
    for name, url in tries:
        for hdr in (UA, BROWSER):
            try:
                r = S.get(url, headers=hdr, timeout=60)
                print(f"    probe {name} ({'browser' if hdr is BROWSER else 'plain'} agent): HTTP {r.status_code}, {r.headers.get('content-type', '')}, {r.text[:120]!r}", flush=True)
                if r.ok and ("json" in r.headers.get("content-type", "") or "<OAI-PMH" in r.text):
                    S.headers.update(hdr)
                    return name
            except requests.RequestException as e:
                print(f"    probe {name}: {e}", flush=True)
    return ""


def harvest(limit: int = 0) -> list[dict]:
    way = cdm_probe()
    if not way:
        raise RuntimeError("every CONTENTdm interface refused this client (see the probes above)")
    print(f"  CONTENTdm: using {way}", flush=True)
    recs: dict[str, dict] = {}
    if way == "webservices":
        ws = CDM + "/digital/bl/dmwebservices/index.php?q="
        names = {c["alias"].strip("/"): c.get("name", "") for c in get(ws + "dmGetCollectionList/json").json()}
        fields = "title!descri!subjec!date!creato!identi!relati!covera!type!format!source!full"
        for term in TERMS:
            start, q = 1, urllib.parse.quote(f"CISOSEARCHALL^{term}^all^and", safe="^")
            while True:
                try:
                    j = get(ws + f"dmQuery/all/{q}/{fields}/nosort/1024/{start}/1/0/0/0/0/0/json").json()
                except Exception as e:
                    print(f"    {term}: {e}", file=sys.stderr); break
                rows = j.get("records") or []
                for r in rows:
                    alias = str(r.get("collection", "")).strip("/")
                    text = ". ".join(x for x in (clean(r.get(f)) for f in ("title", "descri", "subjec", "covera", "creato", "relati", "source", "identi")) if x)
                    rec = recs.setdefault(f"{alias}/{r.get('pointer')}", cdm_rec(alias, r.get("pointer"), clean(r.get("title")), text, clean(r.get("date")), names.get(alias, alias), " ".join(clean(r.get(f)) for f in ("type", "format", "filetype"))))
                    if clean(r.get("full")):
                        save_ocr(rec, clean(r.get("full")))
                start += 1024
                if not rows or start > int((j.get("pager") or {}).get("total") or 0):
                    break
            print(f"    {term!r}: {len(recs)} distinct so far", flush=True)
            if limit and len(recs) >= limit:
                break
    elif way == "site-api":
        for term in TERMS:
            page = 1
            while True:
                try:
                    j = get(CDM + f"/digital/api/search/searchterm/{urllib.parse.quote(term)}/maxRecords/100/page/{page}").json()
                except Exception as e:
                    print(f"    {term}: {e}", file=sys.stderr); break
                items = j.get("items") or []
                for it in items:
                    m = re.search(r"/collection/([^/]+)/id/(\d+)", it.get("itemLink", ""))
                    if not m:
                        continue
                    vals = [clean(f.get("value")) for f in it.get("metadataFields") or [] if isinstance(f, dict)]
                    title = clean(it.get("title")) or (vals[0] if vals else "")
                    recs.setdefault(f"{m.group(1)}/{m.group(2)}", cdm_rec(m.group(1), m.group(2), title, ". ".join(v for v in [title] + vals if v), "", clean(it.get("collectionName") or m.group(1)), clean(it.get("filetype")) + " " + " ".join(vals)))
                tot = int(j.get("totalResults") or 0)
                page += 1
                if not items or (page - 1) * 100 >= min(tot, 5000):
                    break
            print(f"    {term!r}: {len(recs)} distinct so far", flush=True)
            if limit and len(recs) >= limit:
                break
    else:  # OAI-PMH: every record in Dublin Core, kept when it mentions a Greek or Roman term
        import xml.etree.ElementTree as ET
        ns = {"o": "http://www.openarchives.org/OAI/2.0/", "dc": "http://purl.org/dc/elements/1.1/"}
        pat = re.compile(r"\b(" + "|".join(re.escape(t) for t in TERMS) + r")\b", re.I)
        sets, tok = {}, None
        while True:  # collection names, so records can be classed by what the collection holds
            try:
                sroot = ET.fromstring(get(CDM + "/oai/oai.php", {"verb": "ListSets", **({"resumptionToken": tok} if tok else {})}).content)
            except Exception as e:
                print(f"    OAI ListSets: {e}", flush=True)
                break
            for st in sroot.iterfind(".//o:set", ns):
                sets[st.findtext("o:setSpec", "", ns)] = st.findtext("o:setName", "", ns).strip()
            tok = sroot.findtext(".//o:resumptionToken", "", ns)
            if not tok:
                break
        print(f"    OAI: {len(sets)} collections: " + "; ".join(f"{k} = {v}" for k, v in list(sets.items())[:30]), flush=True)
        params, seen, t0 = {"verb": "ListRecords", "metadataPrefix": "oai_dc"}, 0, time.time()
        while params:
            if time.time() - t0 > 100 * 60:
                print("    OAI: time budget reached (100 min); the rest is read next run", flush=True)
                break
            root = ET.fromstring(get(CDM + "/oai/oai.php", params).content)
            for rec in root.iterfind(".//o:record", ns):
                seen += 1
                ident = rec.findtext("o:header/o:identifier", "", ns)  # oai:libmma.contentdm.oclc.org:p15324coll10/123
                m = re.search(r":([^:/]+)/(\d+)$", ident)
                md = rec.find(".//o:metadata", ns)
                if not m or md is None:
                    continue
                val = lambda k: "; ".join(clean(e.text) for e in md.iter("{%s}%s" % (ns["dc"], k)) if e.text)
                title = val("title")
                text = ". ".join(x for x in (title, val("description"), val("subject"), val("coverage"), val("creator"), val("relation"), val("source")) if x)
                if pat.search(text):
                    recs.setdefault(f"{m.group(1)}/{m.group(2)}", cdm_rec(m.group(1), m.group(2), title, text[:3000], val("date"), sets.get(rec.findtext("o:header/o:setSpec", "", ns), rec.findtext("o:header/o:setSpec", "", ns)), val("type") + " " + val("format")))
            tok = root.findtext(".//o:resumptionToken", "", ns)
            params = {"verb": "ListRecords", "resumptionToken": tok} if tok else None
            if seen % 5000 < 200:
                print(f"    OAI: {seen} records read, {len(recs)} kept, {time.time() - t0:.0f} s", flush=True)
            if limit and len(recs) >= limit:
                break
    print(f"  CONTENTdm: {len(recs)} records", flush=True)
    return list(recs.values())


