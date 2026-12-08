# Related records

| Source | Reached through | Information type | Exact keys | Scored evidence |
|---|---|---|---|---|
| Perseus Art & Archaeology | `perseus-aa/perseus-aa.github.io` `_data/metadata.csv` | factual (with art-historical fields) | accession number | metadata, image |
| Perseus Scaife texts | `PerseusDL/canonical-greekLit`, `canonical-latinLit` (English translations) | literary | — | figures named, meaning |
| The Met on CONTENTdm (`libmma.contentdm.oclc.org`) | OAI-PMH (the API, search and thumbnails sit behind a Cloudflare check) | factual (photographs, archives) or art historical (publications), by collection | accession number in metadata | metadata |
| The Met on the Internet Archive | scrape API; OCR text of text items | factual (Met gallery copies) or art historical (publications); academic for JSTOR early content | object ID, accession in metadata and full text | metadata, full text, image |
| Met journals on JSTOR | Crossref (JSTOR has no open search API) | academic | — | metadata |
| The Met's own links | the API snapshot | factual (Wikidata item), conceptual (AAT, Wikidata concepts) | the link itself | — |

Exact matches are kept in full (up to 60 an object); scored candidates up to 12 an object, plus up to 3 literary
passages, at confidence 0.45 or more. Literary matching uses only figures named in titles and subject tags that act
as proper names in the texts (capitalised mid-sentence), excluding the department's culture, period, medium,
classification and object-type words, and names found in more than 3% of passages.
