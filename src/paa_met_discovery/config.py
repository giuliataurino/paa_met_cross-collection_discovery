"""Paths, models, weights and thresholds of the pipeline, in one place."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "docs" / "data" / "dept13"          # the API snapshot (Harvest Met records Action)
OBJECTS_CSV = ROOT / "docs" / "objects.json"         # all objects, from the Met Open Access CSV
WORK = ROOT / "out"                                  # intermediate files (git-ignored)
RECORDS = WORK / "records"                           # harvested records, one JSON-lines file per source
OCR = WORK / "ocr"                                   # full text, cached between runs
IMGCACHE = WORK / "imgcache"                         # image fingerprints, cached between runs
PUBLISH = ROOT / "docs" / "data" / "related"         # what docs/related.html reads

# text encoder: the faceted space recommended by the vector-space tests (bge-small beats MiniLM on culture and period)
MODEL = "BAAI/bge-small-en-v1.5"
IMAGE_MODEL = "sentence-transformers/clip-ViT-B-32"
# facets of an object, as in analysis/vector_space.py (time is not used against free text)
FACET_WEIGHTS = {"what": 0.22, "subject": 0.2, "material": 0.14, "culture": 0.14, "period": 0.1, "maker": 0.08}

# evidence parts of a scored candidate and their weights; confidence = weighted mean of the parts a pair has
WEIGHTS = {"meaning": 0.30, "names": 0.10, "vocab": 0.10, "taxonomy": 0.10, "text": 0.15, "image": 0.25}
LIT_WEIGHTS = {"names": 0.6, "meaning": 0.4}       # literary passages: figures named in both, and closeness in meaning
PART_LABELS = {"meaning": "meaning", "names": "shared names", "vocab": "vocabulary", "taxonomy": "taxonomy", "text": "full text", "image": "image",
               "custody": "chain of custody", "size": "size"}
# dealer's stock cards (Brummer Gallery Records): multimodal evidence, the picture and the chain of custody first
PROV_WEIGHTS = {"custody": 0.25, "image": 0.25, "size": 0.15, "meaning": 0.20, "vocab": 0.05, "names": 0.05, "taxonomy": 0.05}
PROV_MIN_CONF = 0.45    # a card candidate also needs two independent kinds of evidence at 0.5 or more
PROV_PER_CARD, PROV_PER_OBJ = 3, 3
CDMCACHE = WORK / "cdmcache"                         # CONTENTdm IIIF manifests, cached between runs

MIN_COS = 0.50          # first-stage retrieval: cosine of record and object description
RETRIEVE_K = 40         # objects kept per record by the first stage, before reranking
MIN_CONF = 0.40         # scored candidates below this are not kept
GENERIC = 25            # a description shared by more objects cannot single one out
PER_OBJ, LIT_PER_OBJ, MAX_EXACT = 12, 3, 80
LIT_SHORTLIST = 40     # passages per object, chosen by the figures named, that are embedded and scored for meaning
SAME_PHOTO, IMG_FIND = 8, 0.90

EXACT = {1: "object ID", 2: "accession number in the metadata", 3: "accession number in the full text",
         4: "the Met's own link", 5: "editorial citation", 6: "identifier through Wikidata",
         7: "dealer's stock number next to the accession number"}
TYPES = {"factual": "Records of the object itself: catalogue entries, the Met's own records and photographs, identifiers",
         "provenance": "Dealers' records of the object's ownership: Brummer Gallery stock cards (bought from, sold to, dates, photograph)",
         "exhibition history": "Exhibitions it was shown in: catalogues, gallery views, press releases, exhibitions noted on dealers' cards",
         "editorial": "Reference works on vases: Beazley's lists, the Beazley Archive, the Corpus Vasorum Antiquorum",
         "art historical": "Publications, catalogues and archives that discuss it",
         "literary": "Ancient texts that tell of what it shows",
         "conceptual": "Concepts it is tagged with (Getty AAT, Wikidata)",
         "academic": "Journal articles"}
