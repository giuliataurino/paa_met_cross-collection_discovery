"""The Met on the Internet Archive: its image gallery (copies of the Met's own object records, identifiers ending
in the Met object ID: factual) and items it published or contributed (art historical; JSTOR early journal content:
academic), with the OCR full text of text items."""
from __future__ import annotations

import re

import time
import urllib.parse

from .cdm import exhibition
from .common import S, TERMS, clean, get, save_ocr, ocr_path

IA_SCOPE = ('(collection:(metropolitanmuseumofart-gallery) OR creator:("Metropolitan Museum of Art") '
            'OR publisher:("Metropolitan Museum of Art") OR contributor:("Metropolitan Museum of Art"))')


def harvest(limit: int = 0) -> list[dict]:
    words = " OR ".join(f'"{t}"' if " " in t else t for t in TERMS)
    q = f"{IA_SCOPE} AND ({words})"
    recs, cursor = {}, None
    while True:
        p = {"q": q, "fields": "identifier,title,description,subject,date,creator,collection,mediatype", "count": 5000}
        if cursor:
            p["cursor"] = cursor
        j = get("https://archive.org/services/search/v1/scrape", p).json()
        for it in j.get("items", []):
            i = it.get("identifier")
            if not i or i in recs:
                continue
            desc = clean(it.get("description"))[:1500]
            text = ". ".join(x for x in (clean(it.get("title")), desc, clean(it.get("subject")), clean(it.get("creator"))) if x)
            coll = it.get("collection")
            recs[i] = {"source": "ia", "id": i, "title": clean(it.get("title")) or i, "text": text, "date": clean(it.get("date"))[:10],
                       "url": f"https://archive.org/details/{i}", "collection": clean(coll if isinstance(coll, str) else (coll or [""])[0])}
            recs[i]["kind"] = clean(it.get("mediatype"))
            c = recs[i]["collection"].lower()
            recs[i]["type"] = "factual" if c == "metropolitanmuseumofart-gallery" else ("academic" if "jstor" in c else "art historical")
            if recs[i]["type"] == "art historical":  # exhibition catalogues and guides to special exhibitions
                ex = exhibition(recs[i]["title"], desc, recs[i]["date"])
                if ex and re.search(r"exhibit", recs[i]["title"] + " " + desc[:300], re.I):
                    recs[i]["type"], recs[i]["extra"] = "exhibition history", ex
            if it.get("mediatype") == "image":
                recs[i]["image"] = f"https://archive.org/services/img/{i}"
        print(f"  Internet Archive: {len(recs)} of {j.get('total')} items", flush=True)
        cursor = j.get("cursor")
        if not cursor or (limit and len(recs) >= limit):
            break
    return list(recs.values())



def full_text(recs: list[dict], cap: int = 4000, budget_s: float = 60 * 60) -> None:
    """The OCR text (<identifier>_djvu.txt) of Internet Archive text items: digitized catalogues, Bulletins, sale
    catalogues. Cached between runs; capped in number, size (6 MB) and time."""
    from concurrent.futures import ThreadPoolExecutor
    texts = [r for r in recs if r.get("kind") == "texts"][:cap]
    for r in texts:
        if ocr_path(r).exists():
            r["ocr"] = True
    todo = [r for r in texts if not r.get("ocr")]
    print(f"  Internet Archive full text: {len(texts)} text items, {len(texts) - len(todo)} cached, {len(todo)} to fetch", flush=True)
    t0 = time.time()

    def one(r):
        if time.time() - t0 > budget_s:
            return None
        try:
            files = S.get(f"https://archive.org/metadata/{r['id']}/files", timeout=60).json().get("result", [])
            name = next((f["name"] for f in files if f.get("name", "").endswith("_djvu.txt")), None)
            if not name:
                return False
            with S.get(f"https://archive.org/download/{urllib.parse.quote(r['id'])}/{urllib.parse.quote(name)}", timeout=120, stream=True) as resp:
                resp.raise_for_status()
                buf = b""
                for chunk in resp.iter_content(1 << 16):
                    buf += chunk
                    if len(buf) > 6_000_000:
                        break
            save_ocr(r, buf.decode("utf-8", "replace"))
            return True
        except Exception:
            return False

    got = 0
    with ThreadPoolExecutor(4) as pool:
        for k, ok in enumerate(pool.map(one, todo), 1):
            got += bool(ok)
            if k % 200 == 0 or k == len(todo):
                print(f"    {k}/{len(todo)} tried, {got} with full text, {time.time() - t0:.0f} s", flush=True)


