"""Harvest Perseus records for related_match.py.

  paa     Perseus Art & Archaeology catalogue (github.com/perseus-aa/perseus-aa.github.io, _data/metadata.csv):
          records of objects in "New York, Metropolitan Museum of Art", matched to the department by accession
          number; their extra fields (collection history, findspot, inscriptions, Beazley number, condition,
          bibliography) are kept, since the Met API carries none of them
  scaife  Greek and Latin texts in English translation from Perseus (github.com/PerseusDL/canonical-greekLit and
          canonical-latinLit, read on scaife.perseus.org): passages that name a mythological or literary figure
          that the department's titles or subject tags also name. Names are compared after normalising spelling
          (Herakles, Heracles and Hercules are one name; Dionysos and Bacchus too)

Writes analysis/out/related/paa.jsonl, scaife.jsonl and names.json (the department's figures and how often each
appears in the texts).

    python analysis/related_perseus.py --paa PATH/TO/perseus-aa.github.io --texts PATH/TO/canonical-greekLit PATH/TO/canonical-latinLit
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out" / "related"
TEI = "{http://www.tei-c.org/ns/1.0}"
CTS = "{http://chs.harvard.edu/xmlns/cts}"

# Latin and variant names of Greek figures, to one form; then spelling is folded (k -> c, final -os -> -us)
ALIAS = {"hercules": "heracles", "herakles": "heracles", "minerva": "athena", "athene": "athena", "venus": "aphrodite",
         "bacchus": "dionysus", "dionysos": "dionysus", "liber": "dionysus", "jupiter": "zeus", "jove": "zeus", "juno": "hera",
         "mercury": "hermes", "neptune": "poseidon", "mars": "ares", "vulcan": "hephaestus", "hephaistos": "hephaestus",
         "diana": "artemis", "ulysses": "odysseus", "ulixes": "odysseus", "aesculapius": "asclepius", "asklepios": "asclepius",
         "ceres": "demeter", "proserpina": "persephone", "proserpine": "persephone", "cupid": "eros", "amor": "eros",
         "pluto": "hades", "latona": "leto", "aurora": "eos", "saturn": "cronus", "kronos": "cronus", "vesta": "hestia",
         "pollux": "polydeuces", "ajax": "aias", "achilleus": "achilles", "silenos": "silenus", "seilenos": "silenus",
         "satyr": "satyrs", "satyroi": "satyrs", "maenad": "maenads", "amazon": "amazons", "centaur": "centaurs",
         "nike": "nike", "victoria": "nike", "gorgon": "gorgons", "sphinx": "sphinx", "triton": "triton", "eros": "eros"}
KEEP = {"eros", "nike", "triton", "sphinx"}
NOT_FIGURES = {"roman", "romans", "greec", "greece", "greek", "greeks", "nolan", "african", "attic", "italy", "asia", "europe", "east",
               "west", "north", "south", "cyprus", "egypt", "rome", "athens", "god", "gods", "goddess", "king", "queen", "lord",
               "temple", "city", "sea", "river", "mount", "museum", "new", "york", "class", "group", "painter", "workshop",
               "marcus", "gaius", "lucius", "publius", "quintus", "titus", "gnaeus", "julius", "julia", "pius", "aurelius", "flavius"}  # short or Latin-looking names not to fold


def norm(w: str) -> str:
    w = w.lower().strip(".,;:'’\"()[]")
    if w in ALIAS:
        return ALIAS[w]
    if w in KEEP:
        return w
    f = re.sub(r"os$", "us", w.replace("k", "c"))
    return ALIAS.get(f, f)


# ---------------------------------------------------------------- Perseus Art & Archaeology
EXTRA = ["collection_history", "findspot", "context", "inscription", "inscriptions", "beazley_number", "painter",
         "sculptor", "condition_description", "sources_used", "other_bibliography", "subject_description", "commentary",
         "comparanda", "exploration", "documentary_references"]


def strip(v: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", v or ""))).strip()


def paa(site: Path) -> list[dict]:
    csv.field_size_limit(10 ** 9)
    rows = list(csv.DictReader((site / "_data" / "metadata.csv").open(encoding="utf-8", errors="replace")))
    out = []
    for r in rows:
        if r.get("type") != "record" or "Metropolitan Museum" not in (r.get("collection") or ""):
            continue
        acc = (r.get("accession_number") or re.sub(r"^(New York|MMA)\s+", "", r.get("name") or "")).strip()
        acc = re.split(r"[-–,]", acc)[0].strip().lower()  # "1983.101.2-3" -> "1983.101.2"; "03.12.8A" -> "03.12.8a"
        extra = {k: strip(r.get(k, ""))[:1200] for k in EXTRA if strip(r.get(k, ""))}
        text = ". ".join(x for x in (r.get("title"), r.get("summary"), strip(r.get("subject_description", ""))[:600], r.get("material"),
                                      r.get("period"), r.get("style"), r.get("objtype"), r.get("painter"), r.get("sculptor"),
                                      f"Acc. no. {acc}" if acc else "") if x)
        out.append({"source": "paa", "id": r["objectid"], "title": r.get("title") or r.get("name"), "text": text,
                    "date": (r.get("period") or ""), "url": f"https://perseus-aa.github.io/items/{r['objectid']}.html",
                    "collection": " · ".join(x for x in (r.get("objtype"), r.get("name")) if x),
                    "accession": acc, "extra": extra,
                    **({"image": r["image_thumb"].replace("http://", "https://")} if r.get("image_thumb") else {})})
    print(f"  Perseus A&A: {len(out)} records of the Met, {sum(1 for o in out if o['accession'])} with an accession number", flush=True)
    return out


# ---------------------------------------------------------------- Scaife texts
def text_of(el) -> str:
    out = []

    def walk(e):
        tag = e.tag.split("}")[-1]
        if tag in ("note", "bibl", "head", "figure"):
            if e.tail:
                out.append(e.tail)
            return
        if e.text:
            out.append(e.text)
        for c in e:
            walk(c)
        if e.tail:
            out.append(e.tail)
    if el.text:
        out.append(el.text)
    for c in el:
        walk(c)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def passages(path: Path):
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        txt = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#)\w+;", " ", path.read_text(encoding="utf-8", errors="replace"))
        root = ET.fromstring(txt.encode("utf-8"))
    body = root.find(f".//{TEI}body")
    if body is None:
        return

    def rec(e, refs):
        parts = [c for c in e if c.tag == f"{TEI}div" and c.get("type") == "textpart"]
        if not parts:
            if refs:
                t = text_of(e)
                words = t.split()
                ref = ".".join(r for r in refs if r)
                for k in range(0, len(words), 220):  # long leaves (whole books) in pieces, under the same citation
                    yield ref, " ".join(words[k:k + 260])
            return
        for c in parts:
            yield from rec(c, refs + [c.get("n", "")])
    top = body.find(f"{TEI}div")
    yield from rec(top if top is not None else body, [])


def work_info(xml_path: Path) -> tuple[str, str, str]:
    """(author, work title, translation description) from the __cts__.xml files beside the text."""
    author = title = desc = ""
    try:
        tg = ET.parse(xml_path.parent.parent / "__cts__.xml").getroot()
        author = (tg.findtext(f"{CTS}groupname") or "").strip()
    except Exception:
        pass
    try:
        w = ET.parse(xml_path.parent / "__cts__.xml").getroot()
        title = (w.findtext(f"{CTS}title") or "").strip()
        urn = xml_path.stem
        for t in w:
            if t.get("urn", "").endswith(urn):
                desc = re.sub(r"\s+", " ", (t.findtext(f"{CTS}description") or "")).strip()
    except Exception:
        pass
    return author, title, desc


def culture_words() -> set[str]:
    """Every word of the department's culture and period values (Etruscan, Cypriot, Attic…): peoples, not figures."""
    objs = json.loads((ROOT / "docs" / "objects.json").read_text(encoding="utf-8"))
    # and the words of object names, classifications and media (Lekythos, Kylix, Bronze): things, not figures
    words = {norm(w) for o in objs for f in (o[4], o[5], o[6], o[10]) for w in re.findall(r"[A-Za-z]+", f or "")}
    words |= {norm(m.group(0)) for o in objs if (m := re.match(r"[A-Za-z]+", o[3] or ""))}  # first word of the object name
    return words


def department_names() -> Counter:
    """Proper names in the department's subject tags and titles, normalised."""
    objs = json.loads((ROOT / "docs" / "objects.json").read_text(encoding="utf-8"))
    names = Counter()
    for o in objs:
        tags = o[18] if len(o) > 18 and isinstance(o[18], list) else []
        for t in tags:
            for w in str(t).split():
                if w[:1].isupper():
                    names[norm(w)] += 1
        for m in re.finditer(r"(?<=\s)([A-Z][a-z]{2,})\b", o[2] or ""):
            names[norm(m.group(1))] += 1
    return names


def scaife(dirs: list[Path]) -> list[dict]:
    cand = department_names()
    files = [p for d in dirs for p in d.rglob("*eng*.xml")]
    # pass 1: which candidate names behave as proper names in the texts (capitalised mid-sentence) and are not everywhere
    cap, low, df, total = Counter(), Counter(), Counter(), 0
    cache = []
    for p in files:
        try:
            ps = list(passages(p))
        except Exception as e:
            print(f"    skip {p.name}: {e}")
            continue
        cache.append((p, ps))
        for ref, t in ps:
            total += 1
            seen = set()
            for m in re.finditer(r"(?<![\w-])([A-Za-z][a-z]{2,})(?![\w-])", t):
                w = m.group(1)
                n = norm(w)
                if n not in cand:
                    continue
                if w[0].isupper():
                    if m.start() > 2 and t[m.start() - 2] not in ".!?":
                        cap[n] += 1
                else:
                    low[n] += 1
                seen.add(n)
            df.update(seen)
    # figures, not peoples, places as adjectives or vase classes
    not_figure = lambda n: bool(re.search(r"(ian|ean|ic|ese|ish)$", n)) or n in NOT_FIGURES
    peoples = culture_words()
    names = {n for n in cand if cap[n] >= 3 and cap[n] >= 4 * low[n] and df[n] <= 0.03 * total and not not_figure(n) and n not in peoples}
    print(f"  Scaife: {len(files)} translations, {total} passages; {len(names)} of the department's names are figures in the texts", flush=True)
    (OUT / "names.json").write_text(json.dumps({"passages": total, "names": {n: {"objects": cand[n], "passages": df[n]} for n in sorted(names, key=lambda n: -cand[n])}}, indent=1))
    out = []
    for p, ps in cache:
        author, title, desc = work_info(p)
        lang = "latinLit" if "latinLit" in str(p) else "greekLit"
        urn = f"urn:cts:{lang}:{p.stem}"
        for ref, t in ps:
            found = sorted({norm(m.group(1)) for m in re.finditer(r"(?<![\w-])([A-Z][a-z]{2,})(?![\w-])", t)} & names)
            if not found:
                continue
            out.append({"source": "scaife", "id": f"{urn}:{ref}#{len(out)}", "title": f"{author}, {title} {ref}".strip(", "), "text": t,
                        "date": "", "url": f"https://scaife.perseus.org/reader/{urn}{':' + ref if ref else ''}/", "collection": desc[:160] or urn,
                        "names": found})
    print(f"  Scaife: {len(out)} passages name at least one of them", flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--paa", type=Path, help="checkout of perseus-aa/perseus-aa.github.io")
    ap.add_argument("--texts", type=Path, nargs="*", default=[], help="checkouts of PerseusDL/canonical-greekLit and canonical-latinLit")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, recs in (("paa", paa(a.paa) if a.paa else None), ("scaife", scaife(a.texts) if a.texts else None)):
        if recs is None:
            continue
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"  wrote {len(recs)} records to analysis/out/related/{name}.jsonl", flush=True)


if __name__ == "__main__":
    main()
