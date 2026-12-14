# 128K confirmation and E5 development follow-up

**Archived E5 implementation.** This record retains the original high-rank eviction and its historical Holm family. [Corrected five-test table and implementation comparison](../gold_evidence/correction/primary/primary-versions.csv)

All five prespecified effects reproduced on the fixed-position confirmation split. At 128K, refreshing Quest on multivalue gained 60.83 official points and switching from 16-token to 8-token pages on multikey-3 gained 45.33 points. Restoring the target value helped multikey-3 by 13.33 points over Random. In exploratory development, whole-sentence restoration rescued one additional Gold error, and restoring whole QA documents left 30 of 50 answers wrong.

## Runs and analysis release

Slurm accounting at 01:32 EST on December 11, 2026 showed all 31 elements completed with exit code 0:0. All 31 registry records had reached official scoring before outcome analysis. Times are sums of one-H100 allocations. Previously scored Original and oracle anchors contribute no new generations to this table. [Per-element accounting and run IDs](slurm-accounting.csv) · [Run registry](../../provenance/runs/registry.tsv)

| Array and indices | Protocol and split | Elements × generations | H100-hours |
|---|---|---:|---:|
| 26199890, 0–26 | Matched replay, fixed-position confirmation, 9 arms | 27 × 50 = 1,350 | 13.55 |
| 26199890, 27–28 | Matched replay, QA-1 development, Gold and Random | 2 × 50 = 100 | 0.68 |
| 26204229, 0–1 | Matched replay, multikey-3 development, Gold repeat and Gold-needle | 2 × 50 = 100 | 1.25 |
| **Total** | | **31 × 50 = 1,550** | **15.48** |

All new arms used Qwen3-4B-Instruct-2507 at 131,072 context length. The common sparse budget reserved 128 generated positions within a 2,048-position ceiling. Snap used 1,888 voted and 32 protected prompt positions. Confirmation used the same selection, prompt and generation settings as development. Each of three tasks used 150 fresh fixed-position items from the same official pool of 500, with 29 recorded multivalue substitutions and zero missing items. Development used the original RULER_50 positions. [Selection record](../../docs/design/decisions.md) · [Confirmation identity manifest](../../provenance/splits/fixed150-128k/manifest.json)

The analysis freeze was `8f0c947`. The primary script, paired analysis, QA reader and development reference table matched the freeze at analysis time. The frozen primary reader checked the 27 registered config hashes, manifest and source identities, complete disjoint 50-item chunks, output hashes, official item and aggregate scores, and prompt hashes across paired arms. The confirmation and QA inference revision was `48370ca`. The needle audit used `2a3af34`. Each provenance export ties run IDs, revisions and hashes to its split. [Confirmation provenance](provenance.json) · [QA provenance](../gold_evidence/qa1-restoration/provenance.json) · [Needle provenance and summary](../gold_evidence/multikey3-needle/summary.json)

## Five primary comparisons (archived E5 execution)

Scores are official per-item means on a 0–100 scale. The effect is the left arm minus the right arm. Each 95% interval uses 10,000 paired bootstrap draws. E1, E3 and E5 use two-sided exact McNemar tests. E2 uses a two-sided 10,000-draw paired sign permutation test on fractional item scores. Holm correction covers the five tests within each split. Development and confirmation have separate estimates. [Frozen analysis](../../analysis/primary_tests.py) · [Development output](../matched_development/primary-frozen.csv) · [Confirmation output with unrounded values](primary.csv)

| 128K task and comparison | Development difference [95% CI], n=50 | p | Holm p | Confirmation difference [95% CI], n=150 | p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| E1 multikey-2, Snap Correct − Blind | +28.00 [16.00, 40.00] | 1.22e−4 | 4.00e−4 | +26.00 [19.33, 33.33] | 3.64e−12 | 1.46e−11 |
| E1 multikey-2, Snap Correct − Mismatched | +28.00 [16.00, 40.00] | 1.22e−4 | 4.00e−4 | +26.00 [19.33, 33.33] | 3.64e−12 | 1.46e−11 |
| E2 multivalue, Quest Dynamic − Frozen | +63.00 [55.00, 71.00] | 9.999e−5 | 4.00e−4 | +60.83 [55.67, 65.83] | 9.999e−5 | 9.999e−5 |
| E3 multikey-3, Quest p8 − p16 | +36.00 [22.00, 50.00] | 4.01e−5 | 2.00e−4 | +45.33 [36.67, 53.33] | 1.11e−18 | 5.57e−18 |
| E5 multikey-3, Snap Gold − Random | +14.00 [6.00, 24.00] | 0.015625 | 0.015625 | +13.33 [8.00, 18.67] | 1.91e−6 | 3.81e−6 |

| Comparison, left / right | Development scores | Development wins / losses / ties | Confirmation scores | Confirmation wins / losses / ties |
|---|---:|---:|---:|---:|
| Correct / Blind | 28 / 0 | 14 / 0 / 36 | 26 / 0 | 39 / 0 / 111 |
| Correct / Mismatched | 28 / 0 | 14 / 0 / 36 | 26 / 0 | 39 / 0 / 111 |
| Dynamic / Frozen | 100 / 37 | 47 / 0 / 3 | 99.67 / 38.83 | 137 / 0 / 13 |
| p8 / p16 | 46 / 10 | 19 / 1 / 30 | 51.33 / 6.00 | 70 / 2 / 78 |
| Gold / Random | 14 / 0 | 7 / 0 / 43 | 13.33 / 0 | 20 / 0 / 130 |

The two E1 tests share the same Correct arm. Both controls scored zero throughout confirmation. Dynamic improved partial credit on 137 of 150 multivalue cases and lost on none. The E3 page-size result applies to the Quest extrema estimator tested here. E4 was skipped by prior decision. Gold beat Random on 20 multikey-3 items, while 130 remained wrong with value replacement.

## Archived defective E5-QA document restoration on development

All three Snap arms use the same 50 QA-1 items and matched replay. Original reuses the Snap Correct anchor. Each sparse layer and query head received the entire gold document for each Gold item at first replay. All 50 documents fit the replaceable budget, with zero partial restorations. The historical in-place mask uses annotations to expose the same prompt tokens in every head and layer. On these cases its visible token count had median 189 and maximum 478. [Official arm scores](../gold_evidence/qa1-restoration/arms.csv) · [Paired comparisons](../gold_evidence/qa1-restoration/paired.csv) · [Oracle identity, scoring and budget audit](../gold_evidence/paired-audit/README.md)

| Protocol and arm | Official score | Correct / 50 | Documents complete in all heads at replay | Complete in all heads and wrong |
|---|---:|---:|---:|---:|
| Snap Original | 44 | 22 | 0 | 0 |
| Snap Random | 34 | 17 | 0 | 0 |
| Snap Gold | 40 | 20 | 50 | 30 |
| Historical gold in-place mask | 72 | 36 | — | — |

| Left − right | Wins / losses / ties | Difference [95% CI] | Exploratory exact p |
|---|---:|---:|---:|
| Gold − Random | 3 / 0 / 47 | +6 [0, 14] | 0.250 |
| Gold − Original | 6 / 8 / 36 | −4 [−18, 10] | 0.791 |
| Random − Original | 5 / 10 / 35 | −10 [−24, 4] | 0.302 |

Gold restored six Original errors and lost eight previously correct answers. It gained three over Random. The Gold–Random interval includes zero. For context, the same 50-item historical QA panel also scored 92 with the answer-only diagnostic and 90 with gold-token reprefill. Those diagnostic protocols change the input or the visible context.

## Archived defective E5 key and whole-sentence restoration on development

The value-only Gold repeat reproduced all 50 generated sequences token by token and all 50 first-replay selection hashes. Gold-needle reproduced the same starting Gold selection on all 50. Across the 43 historical Gold errors, the median fraction of layer/head pairs seeing the entire key was **4.25% [Q1 2.65%, Q3 7.16%]**. Every error had at least one such pair. The value was complete in every pair, so joint key-and-value completeness equaled key completeness. Snap's prompt selection was fixed across generation steps. Each item used 36 layers × 32 query heads. [Item-level coverage, evictions and scores](../gold_evidence/multikey3-needle/items.csv)

All 50 Gold-needle items had a complete sentence in **100%** of layer/head pairs. Completing the sentence required a median of **43** additional low-score evictions per item/layer/head, with a maximum of **48**. All arms kept the same budget. The change combines added sentence tokens and extra evictions. Their individual contributions cannot be estimated from this comparison.

| Arm | Score | Correct / 50 | Gold-needle wins / losses / ties against this arm |
|---|---:|---:|---:|
| Original | 2 | 1 | 7 / 0 / 43 |
| Random | 0 | 0 | 8 / 0 / 42 |
| Gold, value only | 14 | 7 | 1 / 0 / 49 |
| Gold-needle, whole sentence | 16 | 8 | — |

Only subset position 48 changed from wrong to correct under whole-sentence restoration relative to Gold. At this position 2.60% of Gold's layer/head pairs had the complete key. Across all items, **42/50** answers remained wrong with the whole sentence visible everywhere.

| Error type | Original | Gold | Gold-needle |
|---|---:|---:|---:|
| Complete distractor UUID value | 0 | 0 | 0 |
| True value prefix | 7 | 6 | 6 |
| Repeated output pattern | 38 | 36 | 36 |
| Other | 4 | 1 | 0 |
| **All errors** | **49** | **43** | **42** |

Categories use the recorded priority order from top to bottom. A prefix requires at least four leading hexadecimal digits. The repeat rule also captures repeated character blocks inside malformed UUIDs. Representative multikey-3 development positions at 128K include 0 and 10 for Gold prefixes, 1 and 2 for Gold repetition, and 38 for its other error. Original's other errors include 12 and 27. The raw classifications and output excerpts are in the ignored directory `artifacts/e5-needle-h100-20261210/final/`. [Diagnostic summary and control run IDs](../gold_evidence/multikey3-needle/summary.json) · [Classification rules](../../analysis/e5_needle_results.py)

The published tables retain the registered split for each experiment. The broader development evidence includes time-aligned Quest visibility on multivalue and native QA/CWE/FWE comparisons with the historical oracle panel. [Value emission timing](../matched_development/multivalue-emission/README.md) · [Native and historical oracle outcomes](../gold_evidence/paired-audit/README.md) · [Original development results](../matched_development/REPORT.md)
