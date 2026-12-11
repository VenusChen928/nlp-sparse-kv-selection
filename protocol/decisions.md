# Research decisions

## 2026-12-08 · Organize the study around evidence for the research questions

The RULER_50 reproductions establish the phenomena reported in Methods, Results and Figure 1. Each matched comparison supplies additional evidence about a specific explanation. For example, the native 48 versus 8 Quest scores on 128K multikey-3 motivate measuring UUID-span completeness when page size changes under matched replay. The gold in-place diagnostic motivates testing whether restoring missing evidence at the same budget rescues answers. [Measured scores](../results/ruler_baselines/scores_by_task_length.csv) · [Gold evidence](../results/gold_evidence/oracle_summary.md)

Use the experimental question and protocol to label work across the repository. Record completion separately for each measurement or comparison. Store definitions in `experiments/`, compact measured outputs in `results/`, and scoring and plotting code in `analysis/`. The frozen design governs experiment arms, budgets, tests and splits. [Study plan](FINAL_PROJECT_PLAN.md)

## 2026-12-08 · Language and provenance

Use Chinese for conversation with the author and English for repository documents, experiment records and GitHub updates. Keep original run IDs, dates, commits, paths and hashes in provenance metadata so readers can trace each result to its inputs.

## 2026-12-08 · Move the E3 development contrast to CWE

The authors approved Quest p8 Dynamic versus p16 Dynamic on niah_multikey_3 (primary) and cwe (exploratory contrast). At length 131072, the native p8 and p16 scores were both 100 on niah_single_3, compared with 32.8 and 21.0 on cwe. The latter cell has room to measure changes in both directions. Retain niah_single_3 in the Phase 1 observations only. [Native scores](../results/ruler_baselines/scores_by_task_length.csv)

Affected planned runs comprise the removal of all-visible replay, Snap Correct, Quest p8 Dynamic and Quest p16 Dynamic on niah_single_3, and the addition of Quest p16 Dynamic on cwe, sharing its existing p8 anchor. This changes the base development matrix from 28 to 25 cells (1,250 generations). The five primary tests still use nine arm-by-task cells on the sealed fresh split. No matched runs preceded this decision.

The revised development cost proxy is 8.62 single-GPU hours (previously 9.73). Sum the task-specific native 50-item dataset wall seconds for five FullKV, eleven SnapKV and nine Quest cells, using the p8 timing for both page sizes. The removed cells cost 5,125.69 seconds by this rule and the added cell costs 1,115.95 seconds. Confirmation retains its 8.19-hour proxy. E0 measures the cost of the new implementation and logging separately. [Timing input hashes](../provenance/upstream.json)

## 2026-12-08 · Reserve generated KV within the 2,048-position ceiling

The authors adopted a common reserve of 128 generated positions. At length 131072 each sparse layer/query head may expose at most 1,920 distinct prompt positions, including protected and mandatory positions. Actual generated tokens count once as they enter the cache. The reserve matches the largest output cap in the panel and gives paired arms the same historical prompt allowance from first-token replay through generation.

SnapKV uses 1,888 voted historical positions plus exactly the final 32 protected positions on these long prompts. Its scoring-branch split may precede that window. The earlier split permits private suffix scoring and defines common candidate eligibility. The same counts apply to Correct, Blind, Mismatched, Original, Gold and Random, both E0 SnapKV backends, and the matched needle ablation. Quest Dynamic/Frozen and p8/p16 use the same ceiling including their mandatory tail, record page underfill and report the two full-access layers separately. FullKV all-visible retains unrestricted access. Label replay anchors by unified replay and this reserve. Label historical fixed-2048 measurements by their native access protocols.

The first H100 two-item pilot is **E0 smoke**. Correct/Blind/Mismatched exercise the runner. Official scoring is disabled. After inspection the authors will review proposed qualification tolerances. Approval and a dated decision precede any formal Phase 2 scoring. No numerical tolerance has been adopted.

## 2026-12-08 · Scope and scheduling

Prioritize E0 qualification, shared anchors, the E1/E2/E3/E5 development matrix and cross-method failure analysis. Include QA-1 and multivalue or CWE in the next separately reviewed E0 GPU request and measure each item's wall time and GPU memory at 131072. The authors decide on December 10 whether to use the sealed fresh-150 split. E4 requires a development p8 advantage of at least 10 RULER points on multikey-3 and explicit author approval. P1/P2, full attention recall, extra Random seeds and physical-backend checks beyond E0 are outside the default panel.

## 2026-12-08 · Restore the frozen six-task development matrix

This decision supersedes the earlier same-day CWE contrast amendment. The initial Phase 2 brief explicitly requested switching E3 to CWE because of the native single-3 ceiling. The authors then confirmed dropping the entire single-3 development row and specified 25 cells. Commit `2f911ca` records that instruction. In the subsequent pilot review the authors explicitly restored the original frozen RQ2 contrast and the matrix in `6094655`. Preserve the dated sequence so both configurations remain traceable.

E3 compares Quest p8 Dynamic with p16 Dynamic on niah_multikey_3 (primary) and niah_single_3 (exploratory contrast). Restore all three replay anchors and p16 on single-3. Remove the planned p16 arm from CWE, which retains three anchors and Snap Blind. The six development task rows have 5, 4, 6, 4, 4 and 5 cells in workspace order, for 28 × 50 = 1,400 generations, including 18 shared anchor cells. The native timing proxy returns to 9.73 single-GPU hours. Measure the new setup on short and long outputs before revising this estimate. The five primary tests retain their original definitions. The 150 fresh items per primary cell remain sealed for the December 10 author decision.

The two-item multikey-2 pilot keeps its approved inputs and configuration. The five-task E0 diagnostic roster serves a different purpose from the six-task n=50 panel. The CPU failure analysis includes single-3. Obtain author confirmation before changing any frozen arm, task or contrast, then record the decision, date, rationale and affected cells here.

### Reconciliation with the frozen matrix

| Location checked | Finding and disposition |
|---|---|
| Frozen RQ2 and the workspace matrix | The restored six rows match the original matrix in commit `6094655` byte for byte. The 28 cells include four on single-3 and four on CWE. |
| Experiment alignment and E0 arm list | The earlier amendment also put p16 on CWE in the machine-readable smoke roster and described CWE as the development contrast. The corrected roster removes that p16 diagnostic. The five E0 tasks and six full-panel development tasks have separate denominators. |
| Reporting and scheduling | The prior cost helper counted five tasks and the report renderer printed 1,250 generations. The restored projection covers 1,400 generations. The native timing proxy is 9.73 GPU-hours. An instrumented update requires timings on QA-1 and a long-output task and identifies cells still using a native proxy. |
| Scoring and optional work | The earlier E0 renderer hard-coded numerical thresholds and expected official scores. The H100 pilot is explicitly unscored. Qualification thresholds await author review. E4 requires both the 10-point trigger and approval. QA-1 gold restoration is optional P1 and falls outside this panel. The fresh-150 decision is deferred to December 10. |
| Baseline results and submitted pilot | Native scores, predictions and pinned implementations retain their original checksums. The registered pilot runs only multikey-2. Its approved config remains traceable to its own revision. |

## 2026-12-08 · Adopt qualification tolerances and the matched mask backend

Budget violations and differences in the selected original position IDs for physical/masked SnapKV or gather/masked Quest must both be zero. Compare dynamic selections only on the same input prefix. The reference is dense FullKV for all-visible replay and the matched mask implementation for each sparse backend pair. All arms within a formal sparse experiment use the mask backend. Physical SnapKV and Quest gather are E0 diagnostic applications only. This updates the earlier prospective Quest gather specification. The six-task matrix, estimator, page sizes, selection rules and budgets remain as recorded above.

Aim for identical greedy tokens, decoded text and official per-item scores. At the first differing output token on a common prefix, save its zero-based step, the reference top-1 minus runner-up logit margin, the maximum absolute logit deviation on that step and the downstream answer and score changes. Count a numerical tie flip when the reference margin is strictly smaller than that deviation. Such flips are reportable and permitted because each experimental contrast uses a single mask implementation. Stop and report a divergence when the reference margin is greater than or equal to the maximum deviation, or a text/score discrepancy with no corresponding token divergence. Count each affected pair/item once. Do not compare logits or page IDs after input prefixes differ.

A per-step maximum absolute logit difference above 1.0 or a vocabulary mean absolute difference above 0.25 triggers inspection and reporting. A finite threshold crossing alone does not fail E0. These warning levels were calibrated on just two multikey-2 items and 63 common-prefix steps in the unscored H100 smoke. Record warnings and hard failures independently. [Calibration](../experiments/e0_replay/E0_REPORT.md)

The next submission under review is a four-task qualification array, two to three items per task. Retain ordinary greedy stopping and official output caps. The first development batch requires the authors' review of E0 and covers 18 shared anchor cells of 50. Give a Chinese configuration preview before each submission and await approval. On submission report the array ID, task map, estimated runtime, log paths and status commands, then end the turn. Check once when the authors next request status.

## 2026-12-08 · Queue the 28 development cells behind an automatic E0 verdict

The authors requested one combined submission approval. Four H100 qualification elements run the agreed per-item budget and backend checks and return Slurm success only after the complete element passes, including official per-item score checks. A strict numerical tie flip or a finite logit warning is recorded. A hard discrepancy or incomplete element exits nonzero. Each element preserves its own failure reason independently.

Queue one 28-element development array behind `afterok` on the qualification array master. This replaces the intervening manual approval of the E0 report. Indices 0–17 are the 18 shared anchors and 18–27 are the ten additional frozen cells. The six tasks, 50 items, seed and five primary comparisons stay as specified. Limit running elements to the effective GPU allowance up to six. Size time limits from measured H100 pilot and native timings at twice estimated element time, with three times for multivalue and CWE and rounding up to five minutes. Preserve E4, P1/P2 and fresh-150 for separate decisions. Return after submission. On a later status request, read sacct once and report the observed status and available measurements.

## 2026-12-08 · Final wall time and submission approval

The authors approved joint submission of all four E0 elements and the dependent 28 development cells. Each E0 element receives 60 minutes because a timeout on any one task blocks the whole development array. The existing per-cell estimates govern the development time limits. For future submission previews, introduce each experiment or arm with a one-sentence, plain-language research question before presenting the table.

## 2026-12-08 · Uniform development array time limit

The authors approved one H100 development array `0-27%6` with 120 minutes per element, enforced only by Slurm. The earlier per-cell runtime estimates are for planning. An internal timer could interrupt a healthy run and require repeating it. Submit with `afterok:26003767` while qualification is active. If qualification has already ended, submit directly only after accounting shows all four elements completed with exit code `0:0`. A failed qualification element blocks development.

## 2026-12-09 · Post-result amendment to the E0 numerical tie rule

At the first differing output token on a common prefix, count a numerical tie flip when the reference top-two logit margin is **less than or equal to** the maximum absolute logit deviation on that step. The December 8 rule required a strictly smaller margin. All budget, position-ID, finite-logit, score-accounting and warning checks still apply.

The authors adopted this amendment after seeing the multikey-3 result at subset position 0, source index 118763, generated token 88 (zero-based step 87). SnapKV mask and physical selected identical positions. The reference margin and maximum deviation were both 0.5, and both official item scores were 0. The authors' rationale is that BF16 spacing at the relevant logit magnitude is 0.5. The saved traces preserve the margin and deviation, but lack absolute candidate logits for an independent check of that spacing. Subsequent experimental sparse arms all use the mask implementation. Appendix B will disclose the original failure, the timing and rationale of this post-result amendment, and both verdicts. Preserve the original Slurm exit codes and adjudicate the four elements from their saved outputs on CPU.

After four amended passes, the authors authorize the same 28 development cells as one independent H100 array with concurrency ten and a uniform 120-minute Slurm limit. The experimental budget is 1,400 generations (forecast 9.16 H100-hours). They also authorize preparing and sealing only the identities of the three 150-item confirmation cohorts before analysis freeze. Confirmation inference requires a separate decision.

## 2026-12-10 · Replace the confirmation identities before extraction

The authors approved a fixed-position sample from the same checksummed 500-row official 131072 pools used to prepare RULER_50. Process multikey-2, multivalue and multikey-3 in that order. Within each ten-row block k = 0 through 49, request zero-based source positions 10k+1, 10k+4 and 10k+8, in that order. For an input SHA-256 or target-instance collision with development or a previously accepted confirmation item, try offsets 2, 3, 6, 7, 9 and 0 in that same block, in order. Record the requested position, tried positions, collision reasons and final position. If no candidate remains, record a missing slot and stop before dispatch. The target instance uses the question key and sorted reference values. Screen exact inputs against all 91 development files and target instances against all prepared lengths of the three needle tasks. A source index records provenance and can repeat across distinct inputs. Offset 5 is reserved for development.

Preserve the original seed-42 identity manifest and checksum byte for byte as a superseded archive. Never use it for inference or analysis. Write the new identity list separately and the prepared JSONL under ignored project artifacts. Verify the baseline checksums and subset manifest after extraction. Compare the canonical chat-with-answer-prefix prompts, token length distributions and scaffold with the corresponding development cells on CPU. Stop before proceeding on a missing slot, failed baseline verification or inconsistent prompt processing.

The fixed-position seal contains 150 rows for each task. All 29 substitutions occurred on multivalue. The missing count is zero. Each accepted row records its official pool position, source index, input hash and target-instance hash, with all rejected candidates for every substitution. SHA-256 of the identity manifest is `6e7243fae75ac788327e5e2bc7c810a2c85b43ead2288757175aecaa2e325940`. After materialization all 183 baseline checksum entries, 91 upstream RULER_50 cells, 78 local development cells and the pinned manifest matched. The 450 confirmation rows reproduced the corresponding source-row prompt, with the same normalized scaffold and answer-prefix form as development. All 150 development prompt token hashes matched the earlier saved traces. Rendered lengths differed from the official declared row length by exactly −120 tokens in both splits across the three tasks. [Sealed identities](../manifests/fixed150-128k/manifest.json) · [Per-task length distributions](../manifests/fixed150-128k/prompt-audit.json)

## 2026-12-10 · Analysis freeze and E4 disposition

The immutable Git tag `analysis-freeze-20261210` identifies the freeze commit. Its tree contains the development results, the checked fixed-position identity manifest, the prompt audit, analysis code and the five-row development analysis. Primary tests use official postprocessed per-item scores in RULER points. Pair within task and subset position and verify source index, input hash and true prompt hash. Analyze the 150 new items alone for confirmation. Analyze the development 50 separately and label that family exploratory.

| Test | Task at 131072 | Left minus right | Two-sided test |
|---|---|---|---|
| E1a | niah_multikey_2 | Snap Correct minus Blind | Exact McNemar |
| E1b | niah_multikey_2 | Snap Correct minus Mismatched | Exact McNemar |
| E2 | niah_multivalue | Quest p8 Dynamic minus Frozen | Paired sign-flip permutation, 10,000 draws |
| E3 | niah_multikey_3 | Quest p8 minus p16, both dynamic extrema | Exact McNemar |
| E5 | niah_multikey_3 | Snap Gold minus Random replacement | Exact McNemar |

The effect is the mean within-item difference. For each test, resample paired items 10,000 times with replacement, using NumPy PCG64 seed 42 and the linear 2.5th and 97.5th percentiles. For binary outcomes use twice the smaller exact binomial tail on discordant pairs, capped at one. For E2 compare absolute sums against independent within-item swaps, with seed 42 and p = (1 + number at least as extreme) / 10,001. Apply step-down Holm to exactly the five raw p-values within split. No partial-panel analysis or outcome-dependent replacement is allowed. Both subdivisions of E1 reuse the same Correct run for each chunk. Inspect confirmation scores only after all 27 elements have completed, using the frozen primary analysis.

Skip E4. E3 already includes a primary multikey-3 comparison and the single-3 contrast. E4 would further study a single element of this design. Conclusions on granularity apply to Quest page size under extrema scoring. QA restoration is exploratory and outside the five-test family.

The analysis-freeze commit is `8f0c947db8de3bbb79a918921c0128a88415ea1d`, tagged `analysis-freeze-20261210`. The full commit ID is recorded in this subsequent entry so that the freeze commit can be verified independently.

## 2026-12-10 · Promote QA document restoration to exploratory development

The authors approved Snap Gold and Snap Random on the original 50 QA-1 128K development examples. Reuse the official Snap Correct anchor from array 26086068 index 16. Use the oracle QA gold document spans on the canonical chat token stream. For each item count unique gold positions, positions already protected, and positions within the 1,888 eligible selection slots. The final 32 protected prompt positions remain fixed. If the full document cannot fit, retain existing gold and restore as many missing eligible positions as possible in source-token order. Gold and Random evict the same non-gold slots per head and insert equal numbers. Count partial restoration separately. Stop before any GPU submission if more than ten of 50 items cannot be completely restored. The confirmed budget and mapping are in the workspace matrix.

The prospective 50-item CPU check found 50 full fits, zero partial restorations and 39–404 unique document tokens per item. The recomputed QA prompt hashes match the saved index-16 anchor. The exploratory run meets the fit criterion. [Item-level document fit](../results/gold_evidence/qa1-document-fit.csv)

## 2026-12-10 · Reuse the labeled oracle as a diagnostic

The historical gold in-place mask uses annotations to choose one visible prompt set shared by all layers and heads. It has no enforced token budget. Use it as a diagnostic outside the method arms. At 128K all QA-1 and QA-2 cases fall within 1,920 visible prompt tokens, with maxima of 478 and 733. Compare the historical CWE oracle only to FullKV, which also has unrestricted access. At 128K all 50 CWE cases exceed 1,920 tokens, with a median of 2,082 (162 above budget) and maximum of 2,258 (338 above). Report the excess alongside its scores. The authors closed the proposed additional oracle GPU runs. For CWE and FWE use higher, lower and equal official per-item scores against the appropriate FullKV reference, plus the mean paired difference and a 10,000-draw paired percentile interval. Retain the binary QA breakdown. These descriptive analyses leave the frozen primary family intact.

## 2026-12-10 · Audit development E5 key visibility

Repeat the value-only multikey-3 Snap Gold arm on the original 50 RULER_50 items at 128K to complete the planned key and value logging. Preserve the recorded model, prompt, selection, replacement, seed, budget and decode settings. Record first-replay original position IDs, key, value and joint coverage by sparse layer, query head and generation step, and token-by-token agreement with the historical Gold output. The proposed exploratory whole-needle restoration asks whether a missing key contributes to failures with the value visible. Its target is the sentence from its first word through the terminating period at original prompt coordinates. This work uses development data only and is outside all five primary tests. The value-only repeat is independently approved. The realized evictions for whole-sentence restoration depend on the additional missing tokens in each original head.

The authors approved nested removal for the exploratory whole-needle arm. First reproduce the value-only Gold selection, including its exact evictions. From this selection, fill only missing original sentence token IDs, once each. For each additional missing token evict the lowest-scoring remaining unprotected, non-sentence position, using reverse original top-k slot order to break score ties. The inherited value exchange uses the historical implementation's first eligible slots in descending top-k order. Additional evictions use the low-score end. If an inherited eviction removed a sentence position, the second stage restores it and logs that overlap separately from net losses. Record additional eviction counts for every item, layer and query head, their median and maximum, and whole-sentence visibility after restoration. The additional evictions are a known confound alongside restored sentence content. The comparison has no additional Random arm. Two independent 50-item development elements have a concurrency cap of two and 120 minutes each. At the original Gold's measured 2,184 seconds per 50 items, the two-arm forecast is 1.21 H100-hours before added logging. [Supplemental run definition](../experiments/gold_evidence/README.md)

## 2026-12-11 · Final post hoc exploratory development experiments

After reviewing the confirmation and E5 results, the authors approved nine post hoc exploratory cells on the original 50 RULER_50 items per task at 128K. X1 applies the existing E2 Quest p8 Frozen rule separately to single-3, multikey-2 and multikey-3 to test whether fixing the first selection can reproduce the Snap Correct losses on each task. Compare each to its existing Quest Dynamic and Snap Correct anchors. Frozen retains first-step historical pages, the valid last block and all generated KV.

X2 holds the entire QA-1 gold document or multikey-3 target sentence visible. On each task G-only asks whether the evidence and common scaffolding suffice. G+Random asks what changes when uniformly sampled non-gold context fills each head's previous G+Snap prompt quota. G+Snap reuses QA document Gold and multikey-3 Gold-needle. Include the full rendered prefix preceding the context and final 32 protected tokens in both new arms. Treat any missing historical prefix as a measured or unresolved confound. Use independent PCG64 streams from seed 42 keyed by task, subset position, layer and head. X3 gives Snap Correct full access at layers 0 and 1 on single-3 and multikey-2 to test the contribution of Quest's early dense layers, keeping the other Snap selections and their budgets fixed.

Use three X1 elements and six X2/X3 elements, one H100 each, at most nine simultaneous elements, two hours per element and no dependencies. Deadline for new submissions is 13:00 New York time on December 11. Total approved work is 450 new development generations, with a maximum allocation of 18 H100-hours. All comparisons are descriptive or exploratory, with raw paired p-values outside the frozen five-test Holm family. E4 remains closed.

## 2026-12-11 · Restore the common pre-context prefix in X4 and X5

After seeing X2, the authors approved four final **post hoc exploratory** cells on RULER_50 development at 131072 tokens, 50 items per cell. X4 asks whether restoring the missing prefix changes QA-1 document Gold or multikey-3 whole-needle Gold when Snap chooses the surrounding content. Reconstruct each historical G+Snap mask, protect its full gold unit, and restore only the missing tokens of the same rendered pre-context prefix used by G-only and G+Random. X5 asks whether this prefix helps ordinary Snap Correct on single-3 and multikey-3. Start with its original label-blind selection. The authors clarified that a low-ranked target token remains eligible for eviction in X5. After selection, record the removed original target positions, their per-head occurrence count and the layer/head pairs losing complete target visibility. Publish official scores for all items with any target eviction.

Both interventions replace one position for each missing prefix token in each layer and head. Evict eligible non-prefix positions from the low-score end of Snap's original top-k slot order, protecting the final 32 and, in X4, the complete gold unit. Keep all other slots, the original token coordinates and all generated KV. Verify the reconstructed step-zero mask against the saved Snap Correct hash on each item, plus the historical G+Snap hash on X4. Use the new prefills to measure original position-zero and complete-prefix coverage only for matching hashes. The effect includes the positions displaced to keep the quota at 1,920. These data cannot isolate position zero from the rest of the prefix.

Pair X4 with historical G+Snap, G-only and G+Random. Pair X5 with Snap Correct and Quest p8 Dynamic. Report official per-item scores, wins/losses/ties, raw two-sided exact McNemar tests, error categories and repeat counts. Report target visibility at the first replay and across decode steps. All four cells use the development split and sit outside the frozen primary family. The authors approved one independent H100 array with four concurrent 120-minute elements and an 08:00 New York submission deadline on December 11. This amendment closes the experimental matrix.
