"""Unit tests of the pipeline's identifier and editorial-reference logic (no network, no models)."""
from paa_met_discovery import identifiers, taxonomy


def test_accession_in_text_needs_a_cue_for_short_numbers():
    idx = identifiers.accession_index([{"id": 1, "acc": "06.1021.48"}, {"id": 2, "acc": "41.162"}])
    assert [oi for oi, _ in identifiers.accession_hits("Amphora, New York 06.1021.48, by the Painter", idx)] == [0]
    assert not list(identifiers.accession_hits("costs 41.162 dollars", idx))
    assert [oi for oi, _ in identifiers.accession_hits("Metropolitan Museum, acc. no. 41.162", idx)] == [1]


def test_beazley_taxonomy_from_a_met_record():
    t = taxonomy.from_met({"classification": "Vases", "culture": "Greek, Attic", "objectName": "Amphora",
                           "title": "Terracotta neck-amphora (jar)", "artistDisplayName": "Antimenes Painter", "artistPrefix": "Attributed to"})
    assert t["fabric"] == "Attic" and t["shape"] == "AMPHORA, NECK" and t["painter"] == "antimenes painter"
    assert taxonomy.from_met({"classification": "Gems", "culture": "Greek"}) == {}


def test_editorial_citations():
    found = {(w, loc) for w, loc, _ in taxonomy.citations("ABV 268.27; ARV2 1358.3; Para 118; BAPD 320044; CVA USA 16, pl. 12.1")}
    works = {w for w, _ in found}
    assert {"ABV", "ARV2", "Paralipomena", "BAPD", "CVA4"} <= works


def test_cva_scope_respects_shape_and_accession_date():
    neck = {"fabric": "Attic", "shape": "AMPHORA, NECK"}
    assert [m for m, _ in taxonomy.cva_scope_fit(neck, "", "56.171.13")] == [4]
    assert taxonomy.cva_scope_fit(neck, "", "1986.11.12") == []        # accessioned after fascicule 4 (1976)
    assert taxonomy.accession_year("74.51.1") == 1874 and taxonomy.accession_year("06.1021") == 1906


def test_taxonomy_agreement():
    obj = {"fabric": "Attic", "shape": "AMPHORA, NECK", "painter": "antimenes painter"}
    assert taxonomy.agreement(obj, taxonomy.from_text("Attic black-figure neck-amphora by the Antimenes Painter")) == 1.0
    assert taxonomy.agreement(obj, taxonomy.from_text("Corinthian aryballos")) == 0.0
