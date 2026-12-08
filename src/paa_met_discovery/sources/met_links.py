"""The Met's own links, from the API snapshot: the object's Wikidata item (factual) and the Getty AAT and Wikidata
concepts of its subject tags (conceptual). Through the Wikidata items, the Beazley Archive Pottery Database numbers
that Wikidata records for the department's vases (editorial). Returns records and the exact pairs that link them."""
from __future__ import annotations

import sys

from .common import S


def harvest(objs: list[dict], snap: dict[int, dict]) -> tuple[list[dict], list[tuple[int, int, int]]]:
    recs, pairs, index = [], [], {}

    def rec(url, title, typ, coll, text=""):
        if url not in index:
            index[url] = len(recs)
            recs.append({"source": "met", "id": url, "title": title, "text": text or title, "date": "", "url": url,
                         "collection": coll, "type": typ})
        return index[url]
    for oi, o in enumerate(objs):
        r = snap.get(o["id"])
        if not r:
            continue
        if r.get("objectWikidata_URL"):
            pairs.append((oi, rec(r["objectWikidata_URL"], f"Wikidata item: {o['title']}", "factual", "Wikidata (object item)", o["title"]), 4))
        for t in r.get("tags") or []:
            for key, label in (("AAT_URL", "Getty AAT"), ("Wikidata_URL", "Wikidata")):
                if isinstance(t, dict) and t.get(key):
                    pairs.append((oi, rec(t[key], t.get("term", ""), "conceptual", f"{label} concept"), 4))
    try:
        recs_b, pairs_b = beazley_via_wikidata(objs, start=len(recs))
        recs += recs_b
        pairs += pairs_b
    except Exception as e:  # Wikidata is a bonus; the pipeline does not depend on it
        print(f"  Wikidata Beazley numbers: skipped ({e})", file=sys.stderr)
    print(f"  Met links: {len(recs)} records, {len(pairs)} exact links", flush=True)
    return recs, pairs


def beazley_via_wikidata(objs: list[dict], start: int) -> tuple[list[dict], list[tuple[int, int, int]]]:
    """Find Wikidata's Beazley Archive property by name, then read it for the department's Wikidata items."""
    hits = S.get("https://www.wikidata.org/w/api.php", params={"action": "wbsearchentities", "search": "Beazley Archive Pottery Database",
                                                              "type": "property", "language": "en", "format": "json"}, timeout=60).json().get("search", [])
    if not hits:
        raise RuntimeError("no Beazley Archive property on Wikidata")
    pid = hits[0]["id"]
    fmt = ""
    claims = S.get("https://www.wikidata.org/w/api.php", params={"action": "wbgetclaims", "entity": pid, "property": "P1630", "format": "json"}, timeout=60).json()
    for c in claims.get("claims", {}).get("P1630", []):
        fmt = c["mainsnak"]["datavalue"]["value"]
    qids = {o["wikidata"].rstrip("/").split("/")[-1]: oi for oi, o in enumerate(objs) if o["wikidata"] and o["tax"]}
    recs, pairs = [], []
    keys = list(qids)
    for k in range(0, len(keys), 300):
        vals = " ".join(f"wd:{q}" for q in keys[k:k + 300])
        q = f"SELECT ?item ?v WHERE {{ VALUES ?item {{ {vals} }} ?item wdt:{pid} ?v }}"
        res = S.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"}, timeout=120).json()
        for b in res["results"]["bindings"]:
            qid, v = b["item"]["value"].split("/")[-1], b["v"]["value"]
            url = fmt.replace("$1", v) if fmt else f"https://www.beazley.ox.ac.uk/xdb/ASP/searchOpen.asp"
            recs.append({"source": "editorial", "id": f"BAPD {v}", "title": f"Beazley Archive Pottery Database {v}",
                         "text": f"BAPD {v}", "date": "", "url": url, "collection": "Beazley Archive (number recorded in Wikidata)",
                         "type": "editorial", "work": "BAPD", "locator": v})
            pairs.append((qids[qid], start + len(recs) - 1, 6))
    print(f"  Wikidata {pid}: Beazley numbers for {len(pairs)} of {len(qids)} vases with a Wikidata item", flush=True)
    return recs, pairs
