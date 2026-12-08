# The discovery pipeline

`src/paa_met_discovery/` is one pipeline, run as `python -m paa_met_discovery STAGE` (with `PYTHONPATH=src`) or by the
**Related records** Action. Working files go to `out/` (not committed); the published result to `docs/data/related/`.

| Stage | Module | Writes |
|---|---|---|
| 1. objects | `objects.py`, `vocab.py`, `taxonomy.py` | `out/objects.json`: object ID, accession number, title, description, facets (what, subject, material, culture, period, maker, time), AAT concepts, Beazley taxonomy for vases, picture, Wikidata item |
| 2. harvest | `sources/` (`perseus`, `cdm`, `ia`, `jstor`) | `out/records/<source>.jsonl`, OCR text in `out/ocr/` (cached by the Action) |
| 3. images | `images.py` | `out/images.npz` (perceptual hash and CLIP vector on each side; cache in `out/imgcache/`) |
| 4. match | `match.py`, `sources/met_links.py`, `sources/editorial.py`, `publish.py` | `docs/data/related/related.json.gz`, `meta.json` |
| 5. evaluate (optional) | `evaluate.py` | `docs/data/related/evaluation.json`, `review_sample.csv` |

`run` does all five. Settings (model, weights, thresholds, exact kinds, information types) are in `config.py`.

## What each kind of evidence is

1. **Unique identifiers** (exact, confidence 1, listed first): object ID; accession number in metadata; accession
   number in full text (cue word required for short numbers, e.g. "New York 41.162"); the Met's own Wikidata, AAT and
   Wikidata-concept links; editorial citations (Beazley, BAPD, CVA plate) in a record tied to the object; BAPD numbers
   through the object's Wikidata item.
2. **Metadata**: shared rare names (figures, painters, places), weight 0.10.
3. **Standard vocabularies**: the object's Getty AAT concepts (from `met_harvester.aat` and the Met's AAT tags) that
   the record names, weight 0.10.
4. **Beazley taxonomy**: fabric, technique, shape, painter that agree, less those that conflict, weight 0.10
   (see [EDITORIAL_REFERENCES.md](EDITORIAL_REFERENCES.md)).
5. **Vector space**: the faceted space proposed in the parent repository (`BAAI/bge-small-en-v1.5`; half the whole
   description, half the facet-weighted cosine), scaled to the model by percentiles, weight 0.30. Capped at 0.3 for
   generic descriptions ("Terracotta fragment"), which many objects share.
6. **Full text**: the best OCR passage of a catalogue or Bulletin, weight 0.15; **image**: same photograph by
   perceptual hash (1), otherwise CLIP likeness, weight 0.25.

Confidence is the weighted mean of the parts a pair has; scored candidates below 0.40 are dropped. Records are
retrieved by the vector space first (40 objects a record), then reranked on all the evidence. Scaife passages are
scored by figures named (0.6) and meaning (0.4).

Each row of `related.json.gz` is `[objectID, record, confidence, exact kind (0 = scored), parts, photo-hash distance,
shared names, passage, counterfactual, editorial locator]`.
