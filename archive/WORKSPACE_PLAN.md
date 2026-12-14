# Final experiment status

## Research design

Native Phase 1 covers six methods, 13 tasks and six lengths (50 items per cell). Matched comparisons use 128K, n=50 per RULER_50 development cell and n=150 per fixed-position confirmation cell. The confirmation family contains five paired tests. [Native baselines](report/figures/F1-native.pdf) · [Frozen design](protocol/FINAL_PROJECT_PLAN.md) · [Primary results](report/tables/T-primary.pdf)

## Matched-replay run matrix

| Question | Completed comparison | Scope |
|---|---|---|
| Qualification | E0 dense, sparse and frozen checks | Four qualification tasks. The inclusive boundary amendment and both historical verdicts are retained. [A-E0](report/tables/A-E0.pdf) |
| RQ1 · Question available to the selector | E1 Correct / Blind / Mismatched | Multikey-2 primary. QA-1 and CWE development contrasts. [F2](report/figures/F2-question.pdf) |
| RQ2 · Selection timing | E2 Dynamic / Frozen and X1 timing extension | Multivalue primary. QA-1 and three NIAH development contrasts. [F3](report/figures/F3-refresh.pdf) |
| RQ2 · Page size | E3 p8 / p16 | Multikey-3 primary, single-3 development control. E4 skipped because E3 already measures the contrast and its control. Interpretation is limited to Quest extrema scoring. [F4](report/figures/F4-granularity.pdf) |
| RQ3 · Evidence sufficiency | E5 value Gold / Random, corrected | Same audited low-rank evictions, both splits. Five-arm document/sentence comparison on development. [F5](report/figures/F5-restoration.pdf) · [RQ3](report/tables/T-RQ3.pdf) |
| RQ3 · Oracle diagnostic | Gold in-place mask | QA-1, QA-2 and CWE at 64K and 128K. CWE exceeds the sparse budget at 128K and uses FullKV as its comparator. [Budget audit](report/tables/A-oracle.pdf) |

## December 10 approved follow-up matrix

The original 28 development cells and all 27 confirmation segments completed official scoring. The fixed150 deterministic sample replaced the archived seed-42 list. [Development cells](report/tables/A-development.pdf) · [Confirmation sampling](report/tables/A-split.pdf)

## December 11 final prefix comparisons

X1 timing, X2 surrounding content and X3 dense-layer controls completed on development. X4 and X5 completed and are archived as superseded checks. X4 used the defective Gold starting mask. X5 tested adding the prefix to Original on two retrieval tasks. [Paired comparisons](report/tables/T-exploratory.pdf) · [Controls and superseded arms](report/tables/A-controls.pdf)

## December 11 registered E5 correction

All ten correction elements completed. Corrected E5 uses the existing frozen score analysis and recomputes Holm across the five tests on each split. The high-rank version, its whole-needle and QA derivatives, and the token-exact 3a repeat remain in the appendix. [Correction record](runs/notes/e5-correction-20261211.md) · [Both primary versions](report/tables/A-E5-versions.pdf)

## Final full-prefix control

Both elements of array 26369564 completed official scoring on development (QA-1 document and multikey-3 whole needle). Both start from corrected Snap + Gold and match G+Random on prefix, gold, tail and per-head width. [Run record](runs/notes/rq3-prefix-20261212.md)

## Repository layout

Shared replay and evidence utilities live in [src/kv_selection](src/kv_selection/). The [experiment definitions](experiments/), [analysis scripts](analysis/), [compact results](results/) and [report assets](report/) are tracked. Per-item inference traces, selected positions, raw official submissions and Slurm logs live under ignored `artifacts/`. The [source manifest](provenance/upstream.json) identifies read-only model and benchmark roots. [Registry](runs/registry.tsv) · [Decisions](protocol/decisions.md)
