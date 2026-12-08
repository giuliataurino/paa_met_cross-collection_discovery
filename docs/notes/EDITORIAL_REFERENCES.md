# Editorial references: Beazley and the Corpus Vasorum Antiquorum

For the vases, the reference works are the editorial layer: they fix the taxonomy (fabric, technique, shape,
painter) and give each vase a canonical description and number.

## Beazley taxonomy (`taxonomy.py`)
- **From the Met record** (`from_met`, vases only): fabric from culture (Attic, Corinthian, Laconian, Boeotian,
  Euboean, East Greek, Chalcidian, Etruscan, Apulian, Lucanian, Campanian, Paestan, Sicilian, Cypriot, Minoan,
  Mycenaean, Arretine…); technique where the title or period states it; shape in the Beazley Archive's names, the more
  specific of the object name and the title ("Amphora" + "neck-amphora" → AMPHORA, NECK); painter or group; the
  attribution qualifier (attributed to, manner of, near, related to, workshop of); fragment.
- **From text** (`from_text`): the same facets and any "X Painter / Group / Class" in a catalogue entry or article.
- **Agreement**: facets that agree minus facets that conflict, over the facets both state; none when they share none.

## Beazley's lists and the BAPD
Citations recognised in any record: ABV, ARV² (ARV2, ARV), Paralipomena (Para), Addenda² (Add2), BAPD vase numbers.
A citation in a record already tied to an object (by an identifier) is an **exact editorial reference** with its
locator; it links to the Beazley Archive. The Archive's records are © CARC and its site limits automated access, so
they are not copied: they are reached by link, and BAPD numbers come from the object's Wikidata item (property found
by `wbsearchentities`, values by SPARQL).

## CVA, The Metropolitan Museum of Art
| Met fasc. | CVA USA | Scope | Author | Year |
|---|---|---|---|---|
| 1 | 9 | Arretine relief ware | Christine Alexander | 1943 |
| 2 | 11 | Attic black-figured kylikes | Gisela M. A. Richter | 1953 |
| 3 | 12 | Attic black-figured amphorae | Dietrich von Bothmer | 1963 |
| 4 | 16 | Attic black-figured neck-amphorae | Mary B. Moore, Dietrich von Bothmer | 1976 |
| 5 | 37 | Greek Geometric and Protoattic pottery | Mary B. Moore | 2004 |

A cited plate ("CVA USA 16, pl. 12.1", "CVA Met 4") is exact. A vase whose fabric and shape (and period, for fasc. 5)
fit a fascicule's scope, accessioned before the fascicule appeared (the accession number gives the year: 06.… = 1906,
74.… = 1874, 1989.… = 1989), is a **scope candidate**: confidence 0.4 (0.35 for a fragment), since the Met's records
do not state black-figure; it says which fascicule to check, not which plate.
