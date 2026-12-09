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

## Three limits to know before writing a test

1. **The library carries no strands.** So the exact Hamming picks of his shortlist
   cannot be reproduced from it; that check is property-based until a real run
   supplies strands. Only `fluc_kozak_shortlist10.json` has sequence.
2. **Three things that read as his mistakes are campaign history.** His briefing
   `FLuc_library_generation_and_prioritization.md` (2026-12-09) names three runs:
   run 1 (HBB UTRs, no Kozak, 125 Pareto of 2,171), run 2 (Kozak, still no stop
   codon, **80** of 2,168) and run 3, the authoritative one (TAA fixed, **109** of
   2,173). So "80 Pareto sequences" is run 2, not an error; `deg_score_library.py`
   asserting 1975 nt is run 2 (59 + 1650 + 266, before the stop was added); and
   `fluc_stop_eval_*` is run 3's directory. Runs 1 and 2 are superseded: cite their
   numbers only to explain history.

3. **The seven references are scored under a different mask from the 2,173
   generated designs.** His section 2: generation uses `0-59,1709-1978` (the TAA is
   fixed) and evaluation uses `0-59,1712-1978` (the TAA is inside the evaluated
   CDS); the two differ by about 0.015 of naturalness. The reference rows here
   (FLuc_0001 at 0.8363) carry the earlier convention while the generated rows do
   not, and the `pareto` flag was computed over the mixture. Correct the references
   by 0.013 or more and **Ai01 and Ai17 leave the front**, dominated by 17 beam
   designs. Do not treat `pareto` on a reference row as settled.
