# Met Greek and Roman Art (dept. 13): related records — context summary

## Objective
Branching from [met-harvester-diagnostics-department13](https://github.com/giuliataurino/met-harvester-diagnostics-department13)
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
texts), conceptual (AAT and Wikidata concepts), academic (journal articles). `info_type()` in
`analysis/related_match.py` assigns them from the source and collection.

## Phase 4 — Beyond the API and counterfactuals
- `docs/beyond.html`: ten candidate metadata categories (provenance, exhibition history, references, findspot,
  inscriptions, attribution history, iconography, condition, joins, identifiers) with sources and CIDOC-CRM modelling.
- Counterfactual checks stored with every match: whether an exact match would also be found without its identifier,
  and which evidence each scored candidate hinges on. Notes: `docs/notes/`.

## Files
`analysis/related_sources.py` (CONTENTdm via OAI-PMH, Internet Archive, Crossref for JSTOR, OCR text),
`analysis/related_perseus.py` (Perseus A&A, Scaife), `analysis/related_images.py` (image fingerprints),
`analysis/related_match.py` (matching, types, counterfactuals) → `docs/data/related/` → `docs/related.html`;
run by the **Related records** Action (`.github/workflows/related.yml`).
