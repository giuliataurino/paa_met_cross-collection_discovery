# Met Greek and Roman Art (dept. 13): related records — context summary

## Objective
Branching from [paa_met_semantic_mapping](https://github.com/giuliataurino/paa_met_semantic_mapping)
(diagnostics, field survey, semantic analysis, vector space), this repository links the department's objects to the
records that document them, outside the Met's API: Perseus (Art & Archaeology catalogue, Scaife texts), The Met on
CONTENTdm, The Met on the Internet Archive, the Met's journals on JSTOR, and the Met's own Wikidata and concept links.
The field survey and the vector space of the parent repository decide which descriptive fields and which
similarities the matching uses.

---

## Phase 1 — Exact matches (identifiers)
- Object ID: Internet Archive copies of the Met's own records (`mma_<title>_<objectID>`).
- Accession number: in the metadata of Perseus A&A, CONTENTdm and Internet Archive records, and in the OCR full text
  of digitized catalogues and Bulletins (with the passage).
- The Met's own links: Wikidata item of the object; Getty AAT and Wikidata concepts of its subject tags.

## Phase 2 — Scored candidates (confidence)
- Metadata 0.5 (meaning with all-MiniLM-L6-v2, plus shared rare names), full text 0.2 (best OCR passage), image 0.3
  (perceptual hash for the same photograph, CLIP likeness); weighted mean of the parts a pair has.
- Literary passages (Scaife): figures named in both (normalised spellings, weighted by rarity in the texts) and the
  passage's closeness in meaning to the object's description.

## Phase 3 — Information types
factual (records of the object itself), art historical (publications, catalogues, archives), literary (ancient
texts), conceptual (AAT and Wikidata concepts), academic (journal articles). Each source assigns them from its collection;
editorial (Beazley, CVA) was added in phase 5.

## Phase 4 — Beyond the API and counterfactuals
- `docs/beyond.html`: ten candidate metadata categories (provenance, exhibition history, references, findspot,
  inscriptions, attribution history, iconography, condition, joins, identifiers) with sources and CIDOC-CRM modelling.
- Counterfactual checks stored with every match: whether an exact match would also be found without its identifier,
  and which evidence each scored candidate hinges on. Notes: `docs/notes/`.

## Phase 5 — One pipeline, editorial references, evaluation (2026-12-08)
- `src/paa_met_discovery/`: stages objects → harvest → images → match → evaluate (`python -m paa_met_discovery`),
  replacing `analysis/related_*.py`. Notes: `docs/notes/PIPELINE.md`.
- Evidence: identifiers (6 exact kinds), names, AAT concepts, Beazley taxonomy, the faceted vector space
  (bge-small-en-v1.5), full text, image.
- Editorial type: Beazley lists, BAPD (via Wikidata), CVA Met fascicules 1–5 (citations exact; scope candidates).
  Notes: `docs/notes/EDITORIAL_REFERENCES.md`.
- Evaluation: identifier-hidden ranking, calibration, review sheet. Notes: `docs/notes/EVALUATION.md`.

## Phase 6 — Provenance and exhibition history (2026-12-09)
- Brummer Gallery Records (CONTENTdm p16028coll9): classical stock cards with buyer/seller from IIIF manifests;
  `provenance.py` matches them by chain of custody, card photograph, size and description, with written reasoning.
- Exhibition history: notes on matched cards; CONTENTdm sets read set by set (no longer the whole repository);
  exhibition records typed "exhibition history" on CONTENTdm and the Internet Archive.
- Met object pages (provenance, exhibition history) return HTTP 429 to automated requests; not used.
- Notes: `docs/notes/PROVENANCE.md`. Probe of the sources: `probe.py`, **Probe sources** Action.

## Files
`src/paa_met_discovery/` (config, objects, vocab, taxonomy, identifiers, sources/, images, match, evaluate, publish,
cli) → `docs/data/related/` → `docs/related.html`; run by the **Related records** Action
(`.github/workflows/related.yml`). Tests: `tests/test_discovery.py`.
