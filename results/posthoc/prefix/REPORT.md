# Prefix restoration in matched replay at 128K

**Superseded X4 and X5 diagnostics.** The corrected RQ3 analysis uses the registered low-rank exchange. [Corrected four-arm comparisons](../../gold_evidence/correction/diagnostics/rq3-paired.csv)

With the complete target needle visible, restoring the common prefix increased the multikey-3 G+Snap score from 16 to 66 and reduced the number of wrong generations containing repetition from 42 to 14. Random surrounding context at the same budget still scored 90. On ordinary Snap Correct, the same prefix swap preserved all 100 binary outcomes across single-3 and multikey-3.

## Runs and scoring

Slurm array `26291972` completed all four elements with exit code `0:0`. Official evaluation produced 200 item scores on RULER_50 development. Each element reused its task's 50 original prompts at length 131072. Elapsed allocation time totaled 7,441 seconds, or 2.07 H100-hours. The execution and analysis code was introduced in `88801472c78452b80472115ade12762a99c5638e`. The CPU reader checked registered configuration hashes, retained trace and official score hashes, item identities, prompt hashes and the step-zero reference selectors before pairing the scores. The multikey-3 Snap Correct mask was independently reproduced by both new arms on all 50 items. [Run records](../../../provenance/runs/notes/posthoc-prefix-20261211.md) · [Checksums and revisions for the new and reused runs](provenance.json)

| Element | Development task | New arm | Correct / 50 | Score / 100 | H100 elapsed |
|---|---|---|---:|---:|---:|
| 26291972_0 | QA-1 | G+Snap+prefix | 26 | 52 | 20:15 |
| 26291972_1 | multikey-3 | G+Snap+prefix | 33 | 66 | 36:54 |
| 26291972_2 | single-3 | Snap Correct+prefix | 1 | 2 | 30:48 |
| 26291972_3 | multikey-3 | Snap Correct+prefix | 1 | 2 | 36:04 |

## X4 and X5 paired outcomes

A win means that only the new arm answered correctly. Each row contains 50 paired official item scores. Differences and paired percentile bootstrap intervals are in RULER points. All p-values are two-sided exact McNemar tests, exploratory and unadjusted. These cells were added after seeing X2 and fall outside the five-test Holm family. [Full-precision paired results and visibility](paired.csv)

| Experiment, task | New arm | Reference | New / reference score | Win / loss / tie | Difference [95% CI] | Exact p |
|---|---|---|---:|---:|---:|---:|
| X4, QA-1 | G+Snap+prefix | G+Snap | 52 / 40 | 9 / 3 / 38 | +12 [0, 26] | 0.146 |
| | | G-only | 52 / 72 | 0 / 10 / 40 | −20 [−32, −10] | 0.00195 |
| | | G+Random | 52 / 72 | 0 / 10 / 40 | −20 [−32, −10] | 0.00195 |
| X4, multikey-3 | G+Snap+prefix | G+Snap | 66 / 16 | 25 / 0 / 25 | +50 [36, 64] | 5.96 × 10⁻⁸ |
| | | G-only | 66 / 80 | 6 / 13 / 31 | −14 [−30, 2] | 0.167 |
| | | G+Random | 66 / 90 | 2 / 14 / 34 | −24 [−38, −10] | 0.00418 |
| X5, single-3 | Snap Correct+prefix | Snap Correct | 2 / 2 | 0 / 0 / 50 | 0 [0, 0] | 1 |
| | | Quest p8 Dynamic | 2 / 100 | 0 / 49 / 1 | −98 [−100, −94] | 3.55 × 10⁻¹⁵ |
| X5, multikey-3 | Snap Correct+prefix | Snap Correct | 2 / 2 | 0 / 0 / 50 | 0 [0, 0] | 1 |
| | | Quest p8 Dynamic | 2 / 46 | 0 / 22 / 28 | −44 [−58, −30] | 4.77 × 10⁻⁷ |

## RQ3 with complete evidence

G denotes the whole annotated gold document on QA-1 and the whole target sentence on multikey-3. Every arm exposed its full gold unit in 100% of layer/head pairs at first replay and throughout decoding. G-only, G+Random and G+Snap+prefix all exposed the entire common pre-context prefix and the final 32 prompt positions. G+Random and both Snap arms had 1,920 positions per layer/head, including a mean of 1,800.18 non-gold tokens on QA-1 and 1,844.28 on multikey-3. G-only averaged 63 and 62 non-gold tokens, respectively. [Four-arm scores](rq3.csv) · [Gold and non-gold token counts](../gold-context.csv)

| Development task | G-only | G+Random | G+Snap | G+Snap+prefix |
|---|---:|---:|---:|---:|
| QA-1 | 72 | 72 | 40 | 52 |
| multikey-3 | 80 | 90 | 16 | 66 |

On QA-1 the prefix swap gained six net correct answers, with uncertainty in its paired comparison against the historical mask. Holding prefix, gold and budget fixed, random context gained ten answers over Snap-selected context, with zero losses. On multikey-3 both changes mattered. The prefix swap rescued 25 answers without a loss. With prefix and evidence aligned, G+Random gained another 12 net correct answers over G+Snap+prefix. The latter also trailed G-only descriptively, with p = 0.167. The prefix intervention swaps the missing opening tokens for the lowest-ranked eligible positions in each head. The estimates therefore apply to the entire budget-neutral prefix swap and to these two context-selection policies on the tested prompts. Attribution to position zero alone would require a separate contrast.

## One selection versus reselection at each step

| Development task | Snap Correct | Snap Correct+prefix | Quest p8 Frozen | Quest p8 Dynamic |
|---|---:|---:|---:|---:|
| single-3 | 2 | 2 | 4 | 100 |
| multikey-2 | 28 | — | 38 | 94 |
| multikey-3 | 2 | 2 | 0 | 46 |
| multivalue | 77.5 | — | 37 | 100 |
| QA-1 | 44 | — | 48 | 48 |

Dashes denote tasks outside X5. On both tested retrieval tasks all 50 original Snap Correct outcomes were preserved. The earlier Frozen/Dynamic contrast measures the effect of reselection within Quest. This design measures a prefix swap within Snap. [Five-task matrix](static-versus-refresh.csv)

| X5 task | Snap Correct, first / across | Snap Correct+prefix, first / across | Quest Dynamic, first / across |
|---|---:|---:|---:|
| single-3 | 2.828% / 2.828% | 2.823% / 2.823% | 2.392% / 7.524% |
| multikey-3 | 1.377% / 1.377% | 1.370% / 1.370% | 0.059% / 1.266% |

Visibility measures the fraction of sparse layer/head pairs containing the complete target value. Snap uses all 36 layers in this denominator, Quest uses its 34 sparse layers and also has two fully visible dense layers. Across-step rates average within item and then across the 50 items. The Snap masks are fixed. Complete-value coverage changed by under 0.007 percentage points on either Snap task.

## Error outputs

The UUID columns are mutually exclusive in the historical E5 order. The final column independently flags repeated text anywhere in a wrong raw generation, including ones whose officially submitted text begins with a true-value prefix. There were zero complete distractor UUIDs among the classified misses on these two tasks. [Error counts by category](error-counts.csv) · [Item-level categories and raw repetition flags](error-items.csv)

| Task | Arm | Misses | Distractor UUID | True prefix | Repetition category | Other | Raw misses containing repetition |
|---|---|---:|---:|---:|---:|---:|---:|
| multikey-3 | G-only | 10 | 0 | 1 | 0 | 9 | 0 |
| | G+Random | 5 | 0 | 0 | 2 | 3 | 2 |
| | G+Snap | 42 | 0 | 6 | 36 | 0 | 42 |
| | G+Snap+prefix | 17 | 0 | 0 | 14 | 3 | 14 |
| | Snap Correct | 49 | 0 | 7 | 38 | 4 | 44 |
| | Snap Correct+prefix | 49 | 0 | 6 | 40 | 3 | 45 |
| | Quest p8 Dynamic | 27 | 0 | 25 | 1 | 1 | 7 |
| single-3 | Snap Correct | 49 | 0 | 49 | 0 | 0 | 9 |
| | Snap Correct+prefix | 49 | 0 | 49 | 0 | 0 | 10 |
| | Quest p8 Dynamic | 0 | 0 | 0 | 0 | 0 | 0 |

| QA-1 arm | Misses | Free text missing reference | Incorrect short phrase found in documents | Short phrase absent from documents | Explicit non-answer | Raw misses containing repetition |
|---|---:|---:|---:|---:|---:|---:|
| G-only | 14 | 10 | 3 | 1 | 0 | 0 |
| G+Random | 14 | 11 | 3 | 0 | 0 | 0 |
| G+Snap | 30 | 26 | 0 | 3 | 1 | 3 |
| G+Snap+prefix | 24 | 20 | 3 | 1 | 0 | 0 |

## Original Snap prefix visibility

The original Snap Correct mask matched its historical hash on all 50 prompts of each measured task. Percentages use 57,600 item/layer/head pairs per task. The historical G+Snap masks also matched on all 100 X4 prompts. After restoration, position zero and the entire common prefix were visible in 100% of layer/head pairs on every X4 and X5 item. [Snap Correct prefix audit](snap-anchor-prefix.csv) · [Historical G+Snap prefix audit](../REPORT.md)

| Task | Snap Correct position zero | Snap Correct complete prefix | Historical G+Snap position zero | Historical G+Snap complete prefix |
|---|---:|---:|---:|---:|
| QA-1 | 93.26% | 30.98% | 7.80% | 0.36% |
| single-3 | 93.21% | 30.83% | — | — |
| multikey-3 | 93.27% | 20.84% | 12.69% | 1.83% |
| multikey-2 | — | — | — | — |
| multivalue | — | — | — | — |
| CWE | — | — | — | — |

The multikey-2, multivalue and CWE Snap Correct anchors retained selection hashes and target statistics. Their original per-head prefix IDs could not be recovered from those logs. The available masks show why the prefix interventions start from very different conditions in X4 and X5. Position zero was already visible in over 93% of ordinary Snap heads on each measured task.

## X5 target evictions

| Task | Items with an evicted target / 50 | Distinct target positions, summed within item | Occurrences across layer/head pairs | Heads losing complete target | Items losing a complete-target head |
|---|---:|---:|---:|---:|---:|
| single-3 | 49 | 291 | 383 | 3 | 3 |
| multikey-3 | 45 | 199 | 239 | 4 | 3 |

For single-3 the 49 affected items comprised every subset position except 32. Position 15 scored 100 and the other 48 scored 0. For multikey-3 the 45 affected items comprised every position except 1, 17, 18, 21 and 40. Position 13 scored 100 and the other 44 scored 0. Original Snap and Snap+prefix agreed on each of these scores. The item-level table lists every affected position separately alongside both anchor scores and the original IDs evicted. [Scores of all 94 affected task/item pairs](x5-affected-scores.csv) · [Counts and scores for all 100 pairs](x5-target-evictions.csv) · [Totals](x5-target-eviction-totals.csv)

| Task | Subset position | Heads losing complete target | Snap Correct | Snap Correct+prefix | Quest Dynamic |
|---|---:|---:|---:|---:|---:|
| single-3 | 7 | 1 | 0 | 0 | 100 |
| single-3 | 30 | 1 | 0 | 0 | 100 |
| single-3 | 41 | 1 | 0 | 0 | 100 |
| multikey-3 | 5 | 1 | 0 | 0 | 0 |
| multikey-3 | 12 | 1 | 0 | 0 | 100 |
| multikey-3 | 32 | 2 | 0 | 0 | 0 |
