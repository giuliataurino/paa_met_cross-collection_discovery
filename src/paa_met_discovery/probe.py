"""Diagnostics for the sources that cannot be reached from a workstation sandbox: prints what CONTENTdm's OAI gives
for the Brummer Gallery Records and the exhibition sources, which picture URLs answer, and whether the Met's object
pages (provenance, exhibition history) can be read. Run by the Probe sources Action."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .sources.common import S, UA

CDM = "https://libmma.contentdm.oclc.org"
NS = {"o": "http://www.openarchives.org/OAI/2.0/", "dc": "http://purl.org/dc/elements/1.1/"}
SETS = {"p16028coll9": "Brummer Gallery Records", "p16028coll23": "Kleinberger Galleries Records",
        "p16028coll12": "Press Kits and Press Releases", "p15324coll10": "Met Publications", "p16028coll14": "Met Images",
        "p15324coll8": "Knoedler Exhibition Catalogs"}


def oai(params):
    r = S.get(CDM + "/oai/oai.php", params=params, headers=UA, timeout=120)
    return ET.fromstring(r.content)


def show(rec, full=True):
    md = rec.find(".//o:metadata", NS)
    ident = rec.findtext("o:header/o:identifier", "", NS)
    print(f"  --- {ident}")
    if md is None:
        return
    for el in md.iter():
        if el.text and el.text.strip() and el.tag.startswith("{" + NS["dc"]):
            t = el.text.strip().replace("\n", " ")
            print(f"    {el.tag.split('}')[1]:12} {t if full else t[:200]}")


def main():
    print("== metadata formats")
    for f in oai({"verb": "ListMetadataFormats"}).iterfind(".//o:metadataPrefix", NS):
        print("  ", f.text)
    first = {}
    for s, name in SETS.items():
        print(f"\n== {s} {name}")
        root = oai({"verb": "ListRecords", "metadataPrefix": "oai_dc", "set": s})
        tok = root.find(".//o:resumptionToken", NS)
        print("  completeListSize:", tok.get("completeListSize") if tok is not None else "?", " page:", len(root.findall(".//o:record", NS)))
        recs = root.findall(".//o:record", NS)
        for rec in recs[: (12 if s == "p16028coll9" else 4)]:
            show(rec, full=s == "p16028coll9")
        if recs:
            first[s] = recs[0].findtext("o:header/o:identifier", "", NS)
    # a Brummer search for Greek and Roman cards further in the set
    print("\n== Brummer cards mentioning Greek/Roman (first 3 pages)")
    params, hits, pages = {"verb": "ListRecords", "metadataPrefix": "oai_dc", "set": "p16028coll9"}, 0, 0
    while params and pages < 40 and hits < 10:
        root = oai(params); pages += 1
        for rec in root.iterfind(".//o:record", NS):
            txt = " ".join(e.text or "" for e in rec.iter())
            if re.search(r"\b(greek|roman|etruscan|hellenistic|cypriot|attic)\b", txt, re.I):
                hits += 1
                if hits <= 10:
                    show(rec)
        t = root.findtext(".//o:resumptionToken", "", NS)
        params = {"verb": "ListRecords", "resumptionToken": t} if t else None
    print(f"  {hits} hits in {pages} pages")
    print("\n== picture URLs")
    for s, ident in first.items():
        m = re.search(r":([^:/]+)/(\d+)$", ident)
        if not m:
            continue
        a, p = m.groups()
        for u in (f"{CDM}/digital/api/singleitem/collection/{a}/id/{p}/thumbnail", f"{CDM}/utils/getthumbnail/collection/{a}/id/{p}",
                  f"{CDM}/iiif/2/{a}:{p}/full/400,/0/default.jpg", f"{CDM}/digital/iiif/{a}/{p}/full/400,/0/default.jpg",
                  f"{CDM}/iiif/{a}:{p}/manifest.json", f"{CDM}/digital/iiif-info/{a}/{p}"):
            try:
                r = S.get(u, headers=UA, timeout=60)
                print(f"  {r.status_code} {r.headers.get('content-type', '')[:30]:30} {len(r.content):8} {u}")
            except Exception as e:
                print(f"  ERR {e} {u}")
        break
    print("\n== Met object pages")
    for oid in (247002, 248902, 254819):
        for u in (f"https://www.metmuseum.org/art/collection/search/{oid}",):
            for hdr in (UA, {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}):
                try:
                    r = S.get(u, headers=hdr, timeout=60)
                    h = r.text
                    print(f"  {r.status_code} {len(h):8} provenance={'Provenance' in h} exhibition={'Exhibition History' in h} brummer={'Brummer' in h} {u}")
                    for k in ("Provenance", "Exhibition History"):
                        i = h.find(k)
                        if i > 0:
                            print("   ", k, re.sub(r"<[^>]+>", " ", h[i:i + 700]).split()[:60])
                except Exception as e:
                    print(f"  ERR {e} {u}")


if __name__ == "__main__":
    main()
