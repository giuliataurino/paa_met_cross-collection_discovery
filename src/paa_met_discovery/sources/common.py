"""Shared by the source harvesters: one HTTP session with retries, text cleaning, the search terms that bring up
Greek and Roman material, and the full-text (OCR) cache."""
from __future__ import annotations

import gzip
import html
import re
import sys
import time
from pathlib import Path

import requests

from ..config import OCR

UA = {"User-Agent": "paa_met_cross-collection_discovery (https://github.com/giuliataurino/paa_met_cross-collection_discovery)"}
TERMS = ["greek", "roman", "etruscan", "cypriot", "cyprus", "cesnola", "hellenistic", "attic", "athenian",
         "corinthian", "boeotian", "laconian", "minoan", "mycenaean", "cycladic", "classical antiquities",
         "antiquities", "kylix", "amphora", "krater", "lekythos", "hydria", "oinochoe", "skyphos", "pyxis",
         "red-figure", "black-figure", "sarcophagus", "intaglio", "cameo", "pompeii", "boscoreale", "kouros",
         "stele", "herakles", "dionysos", "athena", "aphrodite", "satyr", "maenad"]

S = requests.Session()
S.headers.update(UA)


def get(url: str, params=None, tries: int = 4, pause: float = 0.4):
    for k in range(tries):
        try:
            r = S.get(url, params=params, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            time.sleep(pause)
            return r
        except (requests.RequestException, ValueError) as e:
            if k == tries - 1:
                raise
            print(f"    retry {k + 1} after {e}", file=sys.stderr)
            time.sleep(2 ** (k + 1))


def clean(v) -> str:
    if isinstance(v, list):
        v = "; ".join(clean(x) for x in v if x)
    if isinstance(v, dict) or v is None:
        return ""
    v = html.unescape(re.sub(r"<[^>]+>", " ", str(v)))
    return re.sub(r"\s+", " ", v).strip()




def ocr_path(rec: dict) -> Path:
    return OCR / rec["source"] / (re.sub(r"[^\w.-]+", "_", rec["id"])[:150] + ".txt.gz")


def save_ocr(rec: dict, text: str) -> None:
    p = ocr_path(rec)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))
    rec["ocr"] = True


def read_ocr(rec: dict) -> str | None:
    p = ocr_path(rec)
    return gzip.decompress(p.read_bytes()).decode("utf-8", "replace") if rec.get("ocr") and p.exists() else None
