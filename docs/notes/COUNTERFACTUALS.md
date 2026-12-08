# Counterfactual reasoning

1. **Matches without their strongest evidence.** Every exact match (object ID, accession) is also scored without
   the identifier; `"found"` in the counterfactual column means the descriptions, full text and pictures alone would
   have proposed it. Identifier-only matches deserve a check: a mistyped accession links unrelated objects firmly.
2. **What each scored candidate hinges on.** Each part (metadata, full text, image) is removed in turn; the parts whose
   removal drops the confidence below 0.45 are listed. No decisive part = robust.
3. **Fields never recorded.** The parent repository's vector-space tests hide classification, culture, period or
   maker and ask the neighbours to recover it; facet ablation measures how far neighbourhoods move.
4. **A complete record.** Objects documented in Perseus A&A (with provenance, findspot, inscriptions) against the rest
   estimate what adding the categories in METADATA_CATEGORIES.md would change, before harvesting them.

Questions to ask of a record: what changes if the attribution, the first owner, the findspot, the date range or the
title were different — and which matches would survive (those on identifiers and pictures, not on names).
