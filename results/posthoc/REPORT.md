# Final exploratory results on RULER_50 at 128K

**Historical RQ3 results.** The report now uses corrected Snap + Gold for both RQ3 tasks. [Updated four-arm table](../../exhibits/tables/T-RQ3.pdf)

The four additional X4/X5 cells completed official scoring. Restoring the common prefix with the whole target sentence visible raised multikey-3 G+Snap from 16 to 66. Equal-budget G+Random scored 90. Restoring the prefix on ordinary Snap Correct preserved every official outcome on both retrieval tasks. [X4 and X5 scores, exact tests and affected items](prefix/REPORT.md)

Fixing Quest p8's first selection reduced its scores on all three new retrieval tasks. On single-3, Dynamic answered all 50 items correctly and Frozen answered two. Giving Snap Correct full access in its first two layers changed the official outcome of just one item across the two tested tasks. When complete gold evidence was visible, changing the remaining prompt positions had task-dependent effects. QA-1 scored 72 with both G-only and G+Random. On multikey-3 the corresponding scores were 80 and 90.

## Completion and protocol

The 05:01 EST accounting snapshot on December 11, 2026 showed nine completed elements, all with exit code 0:0. Each used one H100. These 450 generations used only matched replay on the original 50 development items per task at context length 131,072. X1 reused the E2 Frozen implementation at revision `13ef2f8`. X2 and X3 used `08a3e67`. The CPU reader from that revision checked the recorded configuration, traces, official predictions and item scores, and paired by original source index, input hash and generation-prompt hash. The 23 new and historical run records are identified in the provenance export. [Dispatch record](../../provenance/runs/notes/posthoc-20261211.md) · [Registry](../../provenance/runs/registry.tsv) · [Analysis provenance](provenance.json)

| Array elements | Experiment | Items generated | Allocated H100-hours |
|---|---|---:|---:|
| 26284117_0–2 | X1, fixed Quest p8 selection | 150 | 1.10 |
| 26284862_0–3 | X2, evidence and context | 200 | 1.83 |
| 26284862_4–5 | X3, Snap with layers 0 and 1 dense during answering | 100 | 0.69 |
| **Total** | | **450** | **3.62** |

## Scores, paired comparisons and visibility

Scores are official means on the 0–100 scale. The comparisons report wins/losses/ties for the named arm against the control and a two-sided exact McNemar p-value on the 50 pairs. All p-values are unadjusted and post hoc exploratory. The five confirmation tests were analyzed separately.

For X1 and X3, visibility is the mean percentage of sparse layer/head pairs that contain the complete target value at the first answer step and across answer steps. The across-step calculation averages within each item before averaging over items. Frozen and Snap retain their prompt masks across steps. The CSV also reports coverage over all 36 layers, including dense layers 0 and 1. For X2, the gold unit is a complete document or target sentence, and the other-token count is mean visible non-gold prompt positions per layer/head, including fixed positions. [Paired scores, differences, intervals and visibility](paired.csv) · [Visibility and non-gold counts for all six X2 arms](gold-context.csv)

| Experiment and task | New arm | Score | Complete target, first / across steps | Mean non-gold prompt tokens | Paired result vs first control | Paired result vs second control |
|---|---|---:|---:|---:|---|---|
| X1 single-3 | Quest Frozen | 4 | 2.392% / 2.392% | — | Dynamic 0/48/2, p=7.11e−15 | Snap Correct 2/1/47, p=1 |
| X1 multikey-2 | Quest Frozen | 38 | 2.252% / 2.252% | — | Dynamic 0/28/22, p=7.45e−9 | Snap Correct 9/4/37, p=0.267 |
| X1 multikey-3 | Quest Frozen | 0 | 0.059% / 0.059% | — | Dynamic 0/23/27, p=2.38e−7 | Snap Correct 0/1/49, p=1 |
| X2 QA-1 | G-only | 72 | 100% / 100% | 63.00 | G+Random 1/1/48, p=1 | G+Snap 17/1/32, p=1.45e−4 |
| X2 QA-1 | G+Random | 72 | 100% / 100% | 1,800.18 | G+Snap 17/1/32, p=1.45e−4 | — |
| X2 multikey-3 | G-only | 80 | 100% / 100% | 62.00 | G+Random 0/5/45, p=0.0625 | G+Snap 32/0/18, p=4.66e−10 |
| X2 multikey-3 | G+Random | 90 | 100% / 100% | 1,844.28 | G+Snap 37/0/13, p=1.46e−11 | — |
| X3 single-3 | Snap dense 0–1 | 2 | 2.991% / 2.991% | — | Snap Correct 0/0/50, p=1 | Dynamic 0/49/1, p=3.55e−15 |
| X3 multikey-2 | Snap dense 0–1 | 30 | 2.654% / 2.654% | — | Snap Correct 1/0/49, p=1 | Dynamic 0/32/18, p=4.66e−10 |

## X1 · One selection versus repeated selection

| Development task | Snap Correct, one selection | Snap Correct+prefix, one selection | Quest p8 Frozen, one selection | Quest p8 Dynamic, reselect each step |
|---|---:|---:|---:|---:|
| single-3 | 2 | 2 | 4 | 100 |
| multikey-2 | 28 | — | 38 | 94 |
| multikey-3 | 2 | 2 | 0 | 46 |
| multivalue | 77.5 | — | 37 | 100 |
| QA-1 | 44 | — | 48 | 48 |

The first three Frozen cells came from X1. Their first-step selection hashes and first generated tokens matched the corresponding Dynamic anchors on all 150 pairs. Freezing cost 96, 56 and 46 points on these tasks. Frozen ended close to Snap Correct on the two UUID tasks. X5 tested the prefix swap on those two tasks. The dashes mark the other three tasks. The refresh effect here is measured within Quest. [Updated five-task table](prefix/static-versus-refresh.csv)

Dynamic's sparse-head complete-target percentages at first replay and across steps were 2.392% / 7.524% on single-3, 2.252% / 5.822% on multikey-2 and 0.059% / 1.266% on multikey-3. The corresponding Snap Correct percentages were static at 2.828%, 2.510% and 1.377%. The earlier E2 development results supply the last two rows. Multivalue favors refresh by 63 points, whereas the QA-1 aggregate tie includes two wins and two losses. [Existing anchor measurements](../matched_development/arms.csv) · [E2 development pairings](../matched_development/REPORT.md)

## X2 · Changing the context around fully visible evidence

| RQ3 development task | G-only | G+Random | G+Snap | G+Snap+prefix (X4) |
|---|---:|---:|---:|---:|
| QA-1 | 72 | 72 | 40 | 52 |
| multikey-3 | 80 | 90 | 16 | 66 |

With the common prefix and complete gold aligned, G+Snap+prefix trailed equal-budget G+Random by 20 points on QA-1 and 24 on multikey-3. The original X2 measurements below document the initial prefix difference. [Updated RQ3 table](prefix/rq3.csv) · [Paired tests and raw repetition counts](prefix/REPORT.md)

All 50 items in each arm had the entire requested gold unit in every layer and head. Historical G+Snap scored 40 on QA-1 and 16 on multikey-3. Like G+Random, it used 1,920 prompt positions per head, including on average 1,800.18 and 1,844.28 non-gold tokens, respectively. G-only used 102–467 total positions on QA-1 and 130–143 on multikey-3. Uniform random padding with a single recorded seed added two offsetting answer changes on QA-1. It rescued five answers on multikey-3 with no losses, giving a two-sided exact p-value of 0.0625.

**Prefix differences affect both comparisons with G+Snap.** Both new arms always include the complete initial prefix, including position zero. The QA diagnostic matched all 50 historical selection hashes. In QA G+Snap, 31.59% of prefix-token/head pairs were visible, 0.365% of layer/head pairs saw the entire 31-token prefix and 7.80% saw position zero. The corresponding multikey-3 values for its 30-token prefix were 34.92%, 1.83% and 12.69%. Thus the differences against G+Snap combine context selection with a change in prefix visibility. [QA per-item hash audit](qa-historical-prefix.csv) · [Pre-submission mask audit](x2-audit.json)

**Historical QA in-place oracle.** On the same 50 QA-1 items, G-only and the annotation-driven historical in-place oracle both scored 72 (36/50). A join on the audited subset positions gives one G-only win, one loss and 48 ties. Every G-only mask was a strict subset of its historical oracle mask. The oracle retained 5–23 extra positions (median 12) from the post-context question and template. Aggregate score agreement therefore coexists with differences on two items and in every visible set. [Historical oracle item scores](../gold_evidence/paired-audit/mask-items.csv) · [Exact item geometry](x2-geometry.json)

| Task and error category | G-only | G+Random | G+Snap |
|---|---:|---:|---:|
| QA-1, longer/free text missing an official reference | 10 | 11 | 26 |
| QA-1, short phrase present in a document but missing the reference | 3 | 3 | 0 |
| QA-1, short phrase absent from the normalized documents | 1 | 0 | 3 |
| QA-1, explicit non-answer | 0 | 0 | 1 |
| **QA-1 total errors** | **14** | **14** | **30** |
| multikey-3, complete distractor UUID | 0 | 0 | 0 |
| multikey-3, true value prefix | 1 | 0 | 6 |
| multikey-3, repeated output | 0 | 2 | 36 |
| multikey-3, other | 9 | 3 | 0 |
| **multikey-3 total errors** | **10** | **5** | **42** |

QA-1 categories describe the form of an official miss. The UUID classifier uses the registered order of complete distractor, true prefix, repetition and other. Changing the context coincided with fewer repeated UUID outputs, from 36 with G+Snap to two with G+Random and zero with G-only. [Error counts](error-counts.csv) · [Task, arm and subset position for each error](error-items.csv)

## X3 · Full access in the first two layers

Original Snap selection hashes matched on all 100 items. Opening layers 0 and 1 during answering preserved all 50 official outcomes on single-3 and rescued one multikey-2 answer. Both modified arms still trailed Quest Dynamic by large margins. On these tasks, giving Snap the same two dense layers was insufficient to recover Quest's performance. Including the two dense layers gives complete-target coverage of 8.380% on single-3 and 8.063% on multikey-2 at both the first step and across steps. The sparse-only figures above isolate the other 34 layers.
