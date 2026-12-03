# Fluc campaign (Kozak UTRs) — the professor's published data

Source: his artifact "Fluc Campaign (Kozak UTRs)", read 2026-11-24. These are the
files the artifact publishes, copied verbatim. Nothing here was produced by this
repository, and nothing here is run by the test suite — the scripts are reference,
not code we execute.

They are the fixture every phase-1 exit check in
`docs/architecture/mrna_design_plan.md` is measured against.

## The files

| file | shape | what it holds |
| --- | --- | --- |
| `fluc_kozak_full_library.json` | list, 2180 records | the pooled, deduped library: `nat`, `te`, `hl`, `pareto`, `strategy`. **No strands.** |
| `fluc_kozak_compact.json` | dict by strategy | `greedy`, `beam50`, `beam150`, `t001`, `t025`, `t05` |
| `fluc_kozak_shortlist10.json` | dict | `utr5`, `stop`, `utr3`, `items` — the 10 wet-lab picks, with sequence |
| `fluc_kozak_degradation.json` | dict | his separate PyTorch + ViennaRNA decay scores: `model`, `window`, `stride`, `regions`, `scored` |
| `scripts/` | his code | `pareto_with_strands_kozak.py`, `select10_kozak.py`, `qc_selected10_kozak.py`, `deg_model.py`, `deg_score_library.py` |

## What was already verified against it (2026-11-24)

- The recomputed Pareto front equals his exactly: **113 = 109 generated + 4 references**
  that are themselves on the front.
- Each of the 10 shortlisted designs is on the front, and one falls in each
  naturalness decile.
- All 10 CDS are 1650 nt, translate to the 550 aa protein, with no internal stop.
- The axes genuinely trade off: naturalness x half-life **-0.775**,
  naturalness x TE **+0.517**.
- Four of the seven references are dominated by **nothing**, which is what makes
  "no hit" measurable (see the plan, section 6).

## Two limits to know before writing a test

1. **The library carries no strands.** So the exact Hamming picks of his shortlist
   cannot be reproduced from it; that check is property-based until a real run
   supplies strands. Only `fluc_kozak_shortlist10.json` has sequence.
2. **His own inconsistencies are preserved here, not fixed.** His prose says "80
   Pareto sequences" where the data gives 109; `pareto_with_strands_kozak.py` reads
   `fluc_stop_eval_*` while his documented commands write `fluc_kozak_eval_*`; and
   `deg_score_library.py` asserts a strand length of 1975 while this campaign's
   strands are 1978 (the stop codon was added later). Port the behaviour, not the
   bugs.
