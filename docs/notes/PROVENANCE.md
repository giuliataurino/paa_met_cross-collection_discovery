# Provenance and exhibition history

## The Brummer Gallery Records (`sources/brummer.py`, `provenance.py`)
CONTENTdm collection `p16028coll9` (The Met Cloisters Library and Archives): over 14,000 stock cards of the Brummer
Gallery (New York, 1914–1947): N numbers for New York stock, P for stock shipped from Paris, X for consignments.
OAI gives three records a card: the recto scan, the verso scan, and the described card (stock number and
description, purchase and sale dates, associated cards, sometimes "Exhibited …"). The card's IIIF manifest adds
**Purchased From**, **Sold To**, prices and the gallery's **Brummer Classification**; it is cached in `out/cdmcache/`.
Classical cards are kept (Greek, Roman, Etruscan, Cypriot, Hellenistic…; classification "Greek and Roman …").
The recto scan (IIIF) is the card's picture; its photograph sits at the top left, so the images stage also
fingerprints two crops of it.

## Multimodal reasoning
Each card is compared with objects retrieved by its description (vector space), by its picture (CLIP), by the
credit lines that name the Brummers or the card's buyer, and, for cards sold to the Met, by accession year.

| Evidence | Weight | How |
|---|---|---|
| chain of custody | 0.25 | sold to the Met and accessioned that year or the next two (1.0); sold to a collector the Met's credit line names, e.g. Walter C. Baker (0.85); never sold and "Gift of Ernest Brummer" (0.9); sold to the Met but the Met had it as someone's gift (0.3); sold to another institution (0.1); accessioned while Brummer still held it (0.05); **ruled out** when accessioned before Brummer bought it |
| image | 0.25 | best CLIP likeness of the card (whole, two crops) to the object's picture, scaled 0 at the 99th percentile of a card's objects, 1 at the 99th percentile of best matches |
| size | 0.15 | the card's measurement (inches or cm) against the object's largest dimension: 1 within 5 %, 0 below 60 % |
| meaning, vocabulary, names, taxonomy | 0.20, 0.05, 0.05, 0.05 | as for other records |

Kept when confidence ≥ 0.45, at least two of custody, image, size and meaning are ≥ 0.5, **and** what the object is
agrees: the description (meaning, vocabulary or taxonomy ≥ 0.5), or a close picture (image ≥ 0.6) with a description
that does not contradict (meaning ≥ 0.2). A card scan is mostly typed text, so the picture alone never decides, nor do
paperwork and size. A buyer counts only when the surname is a surname in the credit line ("Frank" in "Gift of Mrs.
Frank Knox" is not).

## First full run (2026-12-09)
1,591 classical cards of 14,105 (748 with the card's photograph, 1,063 with a buyer, 38 sold to the Met, 38 noting
exhibitions); 50 card–object pairs for 30 cards, e.g. N2271 Etruscan bronze oinochoe, sold to the Met 1944 →
44.11.4 (Rogers Fund, 1944); P9011 Hellenistic bronze goose, sold to Mrs. Walter C. Baker 1932 → 1972.118.92
(Bequest of Walter C. Baker, 1971). Exhibition history: 95 links from 13 records, 74 exact (accession numbers in the
catalogues *Greek Art of the Aegean Islands* and *Augustan Art*).

To match again without harvesting: Actions → Related records → Run workflow → rematch = true (uses the last run's
harvest and image fingerprints).
Three candidates a card, three cards an object; near-ties are flagged as ambiguous. Each row carries its reasoning
(column 11 of `related.json.gz`). Exact: a publication giving the stock number next to the accession number (kind 7),
or a card giving the accession number.

## Exhibition history
- Exhibitions noted on a matched card become the object's exhibition history, with the card's confidence.
- CONTENTdm sets read for Greek and Roman material and the Met's exhibitions: Met Images (gallery views of special
  exhibitions), Met Publications (exhibition catalogues), Press Releases, Kharga Oasis, Cloisters Archives, Rare Books,
  Manuscripts, Paper Legacy. A record about an exhibition is typed "exhibition history", with its title, dates and gallery.
- Internet Archive exhibition catalogues are typed the same way. Both are matched like any record: exactly when they
  give the accession number (in metadata or OCR), otherwise scored.
- The Met's object pages (their Provenance and Exhibition History sections) refuse automated requests (HTTP 429), so
  they are not read.
