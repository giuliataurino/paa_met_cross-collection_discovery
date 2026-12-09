"""Diagnostics for sources that cannot be reached from a workstation sandbox (CONTENTdm's richer formats and IIIF
manifests for the Brummer Gallery Records and exhibition sources). Run by the Probe sources Action; read the log."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from .sources.common import S, UA

CDM = "https://libmma.contentdm.oclc.org"
NS = {"o": "http://www.openarchives.org/OAI/2.0/"}


def get_record(ident, prefix):
    r = S.get(CDM + "/oai/oai.php", params={"verb": "GetRecord", "identifier": ident, "metadataPrefix": prefix}, headers=UA, timeout=120)
    root = ET.fromstring(r.content)
    md = root.find(".//o:metadata", NS)
    out = []
    if md is not None:
        for el in md.iter():
            if el.text and el.text.strip():
                out.append((el.tag.split("}")[-1], el.text.strip().replace("\n", " ")[:300]))
    return out


def manifest(alias, ptr):
    r = S.get(f"{CDM}/iiif/{alias}:{ptr}/manifest.json", headers=UA, timeout=120)
    try:
        j = r.json()
    except Exception:
        return f"HTTP {r.status_code} {r.text[:200]}"
    md = j.get("metadata") or []
    return {"label": j.get("label"), "metadata": [(m.get("label"), str(m.get("value"))[:300]) for m in md],
            "canvases": sum(len(s.get("canvases", [])) for s in j.get("sequences", [])) or len(j.get("items", []))}


def first_titled(setspec, n=3, pages=6):
    params, got = {"verb": "ListRecords", "metadataPrefix": "oai_dc", "set": setspec}, []
    for _ in range(pages):
        root = ET.fromstring(S.get(CDM + "/oai/oai.php", params=params, headers=UA, timeout=120).content)
        for rec in root.iterfind(".//o:record", NS):
            txt = " ".join(e.text or "" for e in rec.iter())
            if re.search(r"description|greek|roman|exhibit", txt, re.I) and re.search(r"<|descr", ET.tostring(rec, encoding="unicode")):
                d = [e for e in rec.iter() if e.tag.endswith("description")]
                if d:
                    got.append(rec.findtext("o:header/o:identifier", "", NS))
            if len(got) >= n:
                return got
        t = root.findtext(".//o:resumptionToken", "", NS)
        if not t:
            break
        params = {"verb": "ListRecords", "resumptionToken": t}
    return got


def main():
    for ident in ("oai:libmma.contentdm.oclc.org:p16028coll9/11", "oai:libmma.contentdm.oclc.org:p16028coll9/2"):
        for prefix in ("oai_qdc", "oclcdc"):
            print(f"\n== {prefix} {ident}")
            for k, v in get_record(ident, prefix):
                print(f"  {k:16} {v}")
    for a, p in (("p16028coll9", 11), ("p16028coll9", 9), ("p16028coll9", 10)):
        print(f"\n== manifest {a}/{p}")
        print(json.dumps(manifest(a, p), indent=1)[:2500])
    for s in ("p16028coll12", "p15324coll10", "p16028coll14"):
        ids = first_titled(s)
        print(f"\n== {s}: records with descriptions: {ids}")
        for ident in ids[:2]:
            for k, v in get_record(ident, "oai_qdc"):
                print(f"  {k:16} {v}")
    print("\n== Brummer: does any described card name a buyer? (oai_qdc, 600 records)")
    params, n, shown = {"verb": "ListRecords", "metadataPrefix": "oai_qdc", "set": "p16028coll9"}, 0, 0
    keys = {}
    for _ in range(3):
        root = ET.fromstring(S.get(CDM + "/oai/oai.php", params=params, headers=UA, timeout=120).content)
        for rec in root.iterfind(".//o:record", NS):
            n += 1
            for el in rec.find(".//o:metadata", NS).iter() if rec.find(".//o:metadata", NS) is not None else []:
                if el.text and el.text.strip():
                    keys[el.tag.split("}")[-1]] = keys.get(el.tag.split("}")[-1], 0) + 1
                    if re.search(r"metropolitan|museum", el.text, re.I) and shown < 15 and "rights" not in el.tag:
                        shown += 1
                        print(f"  {rec.findtext('o:header/o:identifier', '', NS)}  {el.tag.split('}')[-1]}: {el.text.strip()[:250]}")
        t = root.findtext(".//o:resumptionToken", "", NS)
        params = {"verb": "ListRecords", "resumptionToken": t}
    print("  fields:", keys)


if __name__ == "__main__":
    main()
