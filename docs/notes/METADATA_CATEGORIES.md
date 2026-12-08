# Candidate metadata categories beyond the API

| Category | Sources | CIDOC-CRM / Linked Art | Type |
|---|---|---|---|
| Provenance | metmuseum.org object pages; Perseus A&A `collection_history`; sale catalogues (IA); archives (CONTENTdm) | E8 Acquisition, E10 Transfer of Custody | factual, art historical |
| Exhibition history | metmuseum.org; Met publications | E7 Activity (exhibition), P16, P7 | art historical |
| References | metmuseum.org; Perseus A&A `sources_used`, `other_bibliography`; JSTOR | E33 / E31 with P70, P67 | academic, art historical |
| Findspot and context | Perseus A&A `findspot`, `context`; excavation archives | E53 Place (Pleiades, TGN), P7 | factual |
| Inscriptions and marks | Perseus A&A `inscription`; epigraphic corpora | E34 Inscription, P128, P190, P72 | literary, factual |
| Attribution history | Beazley Archive (BAPD); Perseus A&A `painter`, `attributed_by` | E13 Attribute Assignment; E42 Identifier | art historical, academic |
| Iconography | Iconclass; Perseus A&A `subject_description` | P62 depicts, P65 shows visual item | conceptual, literary |
| Condition and conservation | Perseus A&A `condition_description` | E14 Condition Assessment, E11 Modification | factual |
| Related objects and joins | accession lots; Perseus A&A `in_whole`, `in_group` | P46, P106, P130 | factual |
| Identifiers in other systems | Wikidata (32% linked), BAPD, Perseus, Pleiades | E42 Identifier, P1 | factual |

The API carries none of these; the ten geography fields are empty for every object. For the objects matched in
Perseus A&A, most have provenance, condition, sources and bibliography, and about two thirds a findspot: one exact link
fills these for an object. A harvester for the Met's object pages would fill provenance, exhibitions and references
for the whole department.
