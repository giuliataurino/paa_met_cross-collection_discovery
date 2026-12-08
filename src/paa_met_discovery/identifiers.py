"""Unique identifiers: Met object IDs, accession numbers (with their variants), and where texts cite them."""
from __future__ import annotations

import re
from collections import defaultdict

ACC = re.compile(r"(?<![\w.])((?:L\.)?\d{2,4}(?:\.\d{1,5}){1,4}[a-z]?)(?!\w|\.\w)")   # a full stop may end the sentence
CUE = re.compile(r"(acc(?:ession)?\.?|no\.|nos\.|inv\.|number|m\.?m\.?a\.?|met|new york)\s*[:#]?\s*$", re.I)
IA_MET_ID = re.compile(r"mma_.*_(\d+)")


def accession_keys(acc: str) -> set[str]:
    """'74.51.365a, b' -> {'74.51.365a', '74.51.365'}; case-folded."""
    a = (acc or "").split(",")[0].strip().lower()
    return {k for k in {a, re.sub(r"[a-z]+$", "", a)} if k}


def accession_index(objs: list[dict]) -> dict[str, list[int]]:
    idx = defaultdict(list)
    for i, o in enumerate(objs):
        for k in accession_keys(o["acc"]):
            idx[k].append(i)
    return idx


def accession_hits(text: str, idx: dict[str, list[int]]):
    """(object index, position) for each accession number cited. Numbers with two or more dots are specific enough
    on their own; one dot needs a cue such as "acc. no." or "New York" just before it."""
    for m in ACC.finditer(text or ""):
        a = m.group(1).lower()
        if a in idx and (a.count(".") >= 2 or CUE.search(text[max(0, m.start() - 18):m.start()])):
            for oi in idx[a]:
                yield oi, m.start()


def snippet(text: str, pos: int, n: int = 120) -> str:
    s = re.sub(r"\s+", " ", text[max(0, pos - n):pos + n]).strip()
    return ("…" if pos > n else "") + s + "…"
