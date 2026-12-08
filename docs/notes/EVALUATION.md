# Evaluation

Optional stage: `python -m paa_met_discovery evaluate [--sample N] [--judged FILE]`, or `match --evaluate`; the Action
evaluates by default (inputs `evaluate`, `sample`) and scores `review/judged.csv` when it is in the repository.

- **Automatic** (no one's time): records tied to one object by object ID or accession number are gold pairs. The
  identifier is hidden; the record is ranked against every object on the evidence alone, with growing sets of
  evidence (meaning; + names; + vocabulary and taxonomy; all evidence). Recall@1, recall@10 and MRR, per kind of exact
  match and per source. Ties count at their expected rank (many objects share a description).
- **Calibration**: in the same identifier-hidden test, the share of the candidates kept (confidence 0.40 or more)
  that is the right object,
  by confidence band.
- **Manual**: `--sample N` writes `docs/data/related/review_sample.csv`, stratified by information type, source and
  confidence band. A curator fills the judgement column (yes / no / unsure) and commits it as `review/judged.csv`;
  the next run reports precision by type, source and confidence.

Results are in `docs/data/related/evaluation.json` and on the related-records page (Evaluation).
