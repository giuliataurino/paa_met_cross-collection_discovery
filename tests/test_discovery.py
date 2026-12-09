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


def test_brummer_card_size_and_exhibitions():
    from paa_met_discovery.sources.brummer import EXHIBITED, size_cm
    assert size_cm("Height 8 1/2 in.") == 21.6 and size_cm("H. 21 cm") == 21.0 and size_cm("no size") is None
    assert [m.group(0) for m in EXHIBITED.finditer("From Costa-Rica; Exhibited Los Angeles Museum, Mar. 1940")] == ["Exhibited Los Angeles Museum, Mar. 1940"]


def test_chain_of_custody():
    from paa_met_discovery.provenance import custody
    card = {"extra": {"purchase date": "1936-12-03", "sold to": "Walter C. Baker", "sale date": "1936-12-07; 1937-03-31"}}
    assert custody(card, {"acc_year": 1972, "credit": "Bequest of Walter C. Baker, 1971"})[0] == 0.85
    assert custody(card, {"acc_year": 1930, "credit": "Rogers Fund, 1930"})[2] is False          # at the Met before Brummer had it
    met = {"extra": {"purchase date": "1930-01-04", "sold to": "Metropolitan Museum of Art", "sale date": "1947-05-02"}}
    assert custody(met, {"acc_year": 1947, "credit": "Rogers Fund, 1947"})[0] == 1.0
    assert custody(met, {"acc_year": 1948, "credit": "Gift of Mrs. Frank S. Williams, 1948"})[0] == 0.3
    unsold = {"extra": {"purchase date": "1930-01-04"}}
    assert custody(unsold, {"acc_year": 1957, "credit": "Gift of Ernest Brummer, 1957"})[0] == 0.9
    other = {"extra": {"purchase date": "1930-01-04", "sold to": "Cleveland Museum of Art", "sale date": "1935"}}
    assert custody(other, {"acc_year": 1950, "credit": "Rogers Fund, 1950"})[0] == 0.1


def test_buyer_surname_must_be_a_surname_in_the_credit_line():
    from paa_met_discovery.provenance import credit_surnames, custody
    assert credit_surnames("Gift of Mrs. Frank Knox, 1953") == {"knox"}
    assert credit_surnames("Purchase, Walter C. Baker Gift, 1956") == {"baker"}
    card = {"extra": {"purchase date": "1926", "sold to": "Miss Larely Frank", "sale date": "1926"}}
    assert custody(card, {"acc_year": 1953, "credit": "Gift of Mrs. Frank Knox, 1953"})[0] is None
