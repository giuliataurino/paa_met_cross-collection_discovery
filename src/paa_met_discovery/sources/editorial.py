"""Editorial reference works for vases: Beazley's lists, the Beazley Archive Pottery Database, and the Met's own
Corpus Vasorum Antiquorum fascicules. One record per work; the matcher links objects to them by citations found
next to an accession number (exact, with the locator) and, for the CVA, by the fascicule's scope (a candidate)."""
from __future__ import annotations

from ..taxonomy import CVA_MET, WORKS


CVA_URLS = {4: "https://www.metmuseum.org/met-publications/attic-black-figured-neck-amphorae-corpus-vasorum-antiquorum-fascicule-4"}


def harvest() -> list[dict]:
    recs = []
    for work, (title, url) in WORKS.items():
        recs.append({"source": "editorial", "id": work, "title": title, "text": title, "date": "", "url": url,
                     "collection": "Beazley" if work != "BAPD" else "Beazley Archive", "type": "editorial", "work": work})
    for met, (usa, title, author, year, scope) in CVA_MET.items():
        recs.append({"source": "editorial", "id": f"CVA{met}", "work": f"CVA{met}",
                     "title": f"CVA USA {usa}, The Metropolitan Museum of Art {met}: {title}",
                     "text": f"Corpus Vasorum Antiquorum, United States of America {usa}, New York, The Metropolitan Museum of Art {met}. {title}. {author}" + (f", {year}" if year else ""),
                     "date": year, "url": CVA_URLS.get(met, "https://www.metmuseum.org/met-publications"), "collection": "Corpus Vasorum Antiquorum",
                     "type": "editorial", "scope": scope})
    return recs
