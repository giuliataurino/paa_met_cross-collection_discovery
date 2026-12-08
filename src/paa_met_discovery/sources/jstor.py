"""Articles of the Metropolitan Museum Journal and The Metropolitan Museum of Art Bulletin, which JSTOR hosts.
JSTOR has no open search API, so their metadata comes from Crossref; each links to its JSTOR page (academic)."""
from __future__ import annotations

import re
import sys

from .common import clean, get

JOURNALS = {"0077-8958": "Metropolitan Museum Journal", "2169-3072": "Metropolitan Museum Journal",
            "0026-1521": "The Metropolitan Museum of Art Bulletin", "1943-2003": "The Metropolitan Museum of Art Bulletin"}


def harvest(limit: int = 0) -> list[dict]:
    recs = {}
    for issn, jname in JOURNALS.items():
        cursor, n = "*", 0
        while cursor:
            p = {"filter": f"issn:{issn}", "rows": 1000, "cursor": cursor, "mailto": "noreply@github.com",
                 "select": "DOI,title,subtitle,abstract,issued,author,URL,container-title,page,volume,issue"}
            try:
                j = get("https://api.crossref.org/works", p, pause=1.0).json()["message"]
            except Exception as e:
                print(f"  Crossref {issn}: {e}", file=sys.stderr)
                break
            items = j.get("items", [])
            for it in items:
                doi = it.get("DOI", "").lower()
                if not doi or doi in recs:
                    continue
                title = clean(" ".join((it.get("title") or []) + (it.get("subtitle") or [])))
                if not title or re.fullmatch(r"(front|back) matter|volume information|.*table of contents.*", title, re.I):
                    continue
                parts = (it.get("issued") or {}).get("date-parts") or [[None]]
                year = str(parts[0][0] or "")
                auth = ", ".join(clean(f"{a.get('given', '')} {a.get('family', '')}") for a in (it.get("author") or [])[:4])
                url = f"https://www.jstor.org/stable/{doi.split('/', 1)[1]}" if doi.startswith("10.2307/") else f"https://doi.org/{doi}"
                recs[doi] = {"source": "jstor", "id": doi, "title": title, "text": ". ".join(x for x in (title, clean(it.get("abstract")), auth) if x),
                             "date": year, "url": url, "type": "academic", "collection": f"{jname}{', vol. ' + str(it.get('volume')) if it.get('volume') else ''}"}
                n += 1
            cursor = j.get("next-cursor") if items else None
            if limit and len(recs) >= limit:
                break
        print(f"  Crossref {issn} ({jname}): {n} articles", flush=True)
    return list(recs.values())


