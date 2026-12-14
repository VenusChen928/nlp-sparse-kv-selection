# 128K sparse KV selection on the RULER_50 development set

**Development results · December 10, 2026 · archived defective E5 execution.** [Corrected E5 and the original Holm family](../gold_evidence/correction/primary/primary-versions.csv) All 28 cells completed and received official scores. The largest paired effect was on four-value retrieval. Refreshing Quest's selection raised the score from 37 to 100. On multikey-2, giving SnapKV the true question raised its score from 0 to 28 against either alternative. On multikey-3, changing Quest from 16-token to 8-token pages gained 36 points. Restoring the true UUID in every SnapKV head gained 14 points over random replacement, yet 43 of 50 answers still failed. All results below use the prepared development items.

## Five primary comparisons

Scores and differences use the official 0–100 scale. Each row pairs the same 50 inputs. A win means the left arm earned a higher score on that item. Intervals are two-sided 95% percentile intervals from 10,000 paired item-bootstrap draws with seed 42. The same 50 multikey-2 items contribute to both E1 comparisons. The intervals are descriptive and unadjusted. The five-test Holm procedure is reserved for fresh confirmation. [Paired results, including exact McNemar tests for binary outcomes](paired.csv)

| Experiment | Task | Left vs right | Scores | Difference [95% CI] | Wins / losses / ties |
|---|---|---|---:|---:|---:|
| E1 | multikey-2 | Correct vs Blind | 28 / 0 | +28 [16, 40] | 14 / 0 / 36 |
| E1 | multikey-2 | Correct vs Mismatched | 28 / 0 | +28 [16, 40] | 14 / 0 / 36 |
| E2 | multivalue | Dynamic vs Frozen | 100 / 37 | +63 [55, 71] | 47 / 0 / 3 |
| E3 | multikey-3 | Quest p8 vs p16 | 46 / 10 | +36 [22, 50] | 19 / 1 / 30 |
| E5 (archived defective) | multikey-3 | Gold vs Random replacement | 14 / 0 | +14 [6, 24] | 7 / 0 / 43 |

![Five paired development score differences and their 95% bootstrap intervals](primary-contrasts.png)

## All 28 official scores

Every arm used unified replay, 131072 context-length files and 50 examples. Of 1,400 item-by-arm generations, 300 were distinct task/item identities. Snap Correct is the reference for Snap variants and Quest p8 Dynamic for Quest variants. FullKV supplies the all-visible reference for both sparse anchors. The downloadable arm table includes the difference against each reference, first-replay and across-step visibility, and output-cap hit fractions. [Arm-level results](arms.csv) · [Official item scores and input hashes on HPC](../../artifacts/matched-h100-20261209/dev-analysis-final/official_items.csv)

| Task | FullKV replay | Snap Correct | Quest p8 Dynamic | Additional arms and scores |
|---|---:|---:|---:|---|
| niah_multikey_2 | 96 | 28 | 94 | Snap Blind 0, Snap Mismatched 0 |
| niah_multivalue | 100 | 77.5 | 100 | Quest Frozen 37 |
| niah_multikey_3 | 100 | 2 | 46 | Quest p16 10, archived defective Snap Gold 14, Snap Random replacement 0 |
| niah_single_3 | 100 | 2 | 100 | Quest p16 100 |
| cwe | 31 | 10 | 30.6 | Snap Blind 4.2 |
| qa_1 | 50 | 44 | 48 | Snap Blind 28, Quest Frozen 48 |

The pinned NVIDIA/RULER evaluator scores the postprocessed continuation. Multivalue credits each of four reference values and CWE credits the fraction of reference words present. The single-target retrieval tasks receive binary credit for a matching reference string and QA-1 accepts any listed reference. Extra text can coexist with official credit, including on outputs that reach the cap.

## What changed in the evidence and the answers?

**E1. Does knowing the question help SnapKV keep the right evidence?** On multikey-2 the true key was present or replaced in both the scoring question and its answer prefix. Generation always used the true prompt. Across the three arms, the 50 records agreed on the generation-prompt hash, candidate boundary, scoring suffix lengths, protected positions and designated distractor identity within item. Under Correct, 14 answers contained the target. Mismatched produced the designated distractor value in only 2 answers, even though distractor visibility increased. The adverse effect of the mismatched question usually appeared as loss of target retrieval. [Selection and output counts](mechanisms.json)

| multikey-2 Snap arm | Heads with complete target | Mean target-token coverage | Heads with complete designated distractor value | Target only / distractor only / both / neither |
|---|---:|---:|---:|---:|
| Correct | 2.510% | 6.983% | 4.826% | 14 / 0 / 0 / 36 |
| Blind | 0.043% | 0.215% | 6.358% | 0 / 1 / 0 / 49 |
| Mismatched | 0.054% | 0.202% | 13.111% | 0 / 2 / 0 / 48 |

“Complete” counts individual sparse layer/query-head pairs. Output categories count mentions of either exact value in the official postprocessed continuation. On CWE the Correct–Blind difference was +5.8 points [3.2, 8.6], with 25 wins, 2 losses and 23 ties. On QA-1 it was +16 [4, 28], with 9 wins, 1 loss and 40 ties. CWE showed a smaller effect than multikey-2, but its difference was positive.

**E2. Does choosing pages again during generation help?** On both multivalue and QA-1, Dynamic and Frozen started with identical selected positions and first output tokens on all 50 pairs. Dynamic emitted all 200 gold values on multivalue. Frozen emitted 74. All 200 values were already completely visible in at least one sparse head at first replay, so there were zero initially absent values to attribute to later recovery by that criterion. Dynamic pages retained an average 70.7% overlap with the preceding step on multivalue, averaging transitions within each item first. Refresh changed the distribution of access as the answer unfolded. The experiment supports a benefit from refresh but does not identify which head or step caused an individual value to be emitted. On QA-1 both arms scored 48, with 2 wins, 2 losses, 46 ties and a difference interval of [−8, 8]. An aggregate tie therefore includes four changed outcomes. [Refresh and value counts](mechanisms.json)

**E3. Does page size change retrieval under the same extrema estimator?** On multikey-3, p8 won 19 discordant pairs and lost one. At replay, p8 actually had fewer sparse heads with a complete target UUID than p16. Its selected positions contained a smaller proportion of distractor tokens. Across output steps it also had higher mean target-token coverage. These findings support the page-size effect. They leave its mechanism open, because coverage and distractor exposure change together and later queries depend on earlier output. On single-3 both page sizes scored 100 on all 50 items. [All visibility estimates](arms.csv)

| multikey-3 Quest arm | Full target at replay | Target-token coverage at replay | Distractor share at replay | Full target across steps | Target-token coverage across steps | Distractor share across steps |
|---|---:|---:|---:|---:|---:|---:|
| p8 | 0.059% | 2.67% | 30.76% | 1.27% | 6.61% | 40.19% |
| p16 | 0.186% | 3.45% | 46.92% | 1.30% | 4.27% | 51.13% |

Two paired examples show how task averages relate to individual answers. On multivalue position 3 (source index 478475), Dynamic returned all four values and Frozen returned none. On multikey-3 position 2 (105425), p16 returned the correct UUID and p8 failed. This was the single p16-only win.

**E5 (archived defective execution). How many failures does replacing missing evidence repair?** Original SnapKV answered 1/50 correctly, Random replacement 0/50 and Gold 7/50. Gold rescued 6 of the 49 Original errors (12.2%), retained the original success and introduced zero regressions. Random rescued zero Original errors and lost the original success. Gold restored the entire target UUID in every sparse head on all 50 items, yet 43 still earned zero. Each of the three Snap arms hit the 128-token cap on all 50 items. These conclusions concern official credit under that cap. At subset position 3 (source index 190811) only Gold among the three answered correctly. At position 0 (118763), Gold began with the correct UUID prefix and repeatedly emitted the middle groups before reaching the cap. [Rescue and residual-error positions](mechanisms.json)

## The 48 historical SnapKV errors on single-3

All 48 original errors remained wrong under matched replay. In every case at least one head retained the entire UUID. Across these cases the median fraction of layer/head pairs with a complete UUID was **2.47%** (range 0.61–6.34%, or 7–73 out of 1,152 pairs). Median target-token coverage was 18.63%. Thus explicit complete evidence was available in a small share of heads, and that access alone was insufficient for correct generation. The logs measure visibility and cannot establish which heads actually used it. One of the two originally correct items also became wrong, yielding the replay score of 2. [Access-by-outcome counts](single3-visibility.csv) · [48 joined cases on HPC](../../artifacts/dev-matched-20261209a-niah_single_3-snap_correct/single3_native_errors_replay.csv)

| Evidence at first replay | Still wrong | Rescued |
|---|---:|---:|
| No head saw any target token | 0 | 0 |
| Some target tokens visible, no head saw the whole UUID | 0 | 0 |
| At least one head saw the whole UUID | 48 | 0 |

The native error set consisted of 43 well-formed UUIDs absent from the context and five malformed answers. Of the 43, 16 preserved at least half of the true UUID's hex digits from the left, and the other 27 had shorter matching prefixes. At position 0 (source index 76223), the replay prediction began with the correct two UUID groups and then diverged, even though 28 of 1,152 layer/head pairs had the full value. Native per-head selections were not logged, so this linkage describes access during replay. [Historical error classifications](../failure_analysis/README.md)

## Which native-protocol differences persisted?

The six-method RULER_50 baseline reproduction covers 13 tasks and six lengths. At 128K, native Random KV Drop and StreamingLLM averaged 10.51 and 11.31 across tasks. Their multikey-2 scores were both 0, while native SnapKV scored 30 and Quest p8 scored 94. The native multikey-3 p8/p16 gap was 40 points and the native single-3 SnapKV/Quest p8 gap was 96 points. Those observations motivated the paired experiments. The table uses the same 50 item identities per task and shows **native → unified replay**. SnapKV and Quest use their respective fixed-2048 native access protocols in the left value. The right value includes final-token replay and the 128-position reserve. [Native baseline tables](../ruler_baselines/scores_by_task_length.csv) · [Item-matched protocol changes for all 20 comparable cells](native-replay.csv)

| Task | FullKV | Snap Correct | Quest p8 | Quest p16 |
|---|---:|---:|---:|---:|
| multikey-2 | 96 → 96 | 30 → 28 | 94 → 94 | — |
| multivalue | 100 → 100 | 77 → 77.5 | 100 → 100 | — |
| multikey-3 | 100 → 100 | 4 → 2 | 48 → 46 | 8 → 10 |
| single-3 | 100 → 100 | 4 → 2 | 100 → 100 | 100 → 100 |
| CWE | 31 → 31 | 10.4 → 10 | 32.8 → 30.6 | — |
| QA-1 | 52 → 50 | 48 → 44 | 50 → 48 | — |

Across protocols the multikey-3 page-size gap was 40 → 36 points and the single-3 Quest p8 advantage over SnapKV was 96 → 98 points. On CWE, Quest p8's native 1.8-point lead over FullKV became a 0.4-point deficit. FullKV replay also changed some outputs under unrestricted visibility. On CWE it improved two item scores and lowered two, preserving the mean. On QA-1 it lost one previously correct answer.

## Measurement, accounting and limitations

All 28 elements of H100 array **26086068** exited `0:0`. The first started December 9 at 07:13:44 and the last finished at 21:02:56, New York time. Total Slurm allocation time was **11.83 H100-hours** (42,572 seconds), against the 9.16-hour forecast. Each item retains its prompt and input hashes, original subset position, upstream index, output and official score. The CPU analysis verified the 28 registered configurations and 1,400 official item scores, including each task's aggregate. The retained-file checksums passed for all 28 runs. [Run provenance and hashes](provenance.json) · [Run registry](../../provenance/runs/registry.tsv)

The model was Qwen3-4B-Instruct-2507, BF16, greedy, with its matched tokenizer, seed 42 and the true RULER chat answer prefix. Output caps were 128 tokens for the retrieval tasks, 120 for CWE and 32 for QA-1. The final prompt token was replayed at its original RoPE position. All experimental sparse arms used masks and retained a dense backing KV cache. FullKV made all positions visible. The following counts include logging overhead in the measured runs. The GPU peak is PyTorch allocated memory. [Per-cell accounting, cap hits and timing](mechanisms.json)

| Family | Cells / generations | Historical prompt positions per sparse head | Selection, metadata and dense layers | Highest sparse total observed | Outputs reaching cap |
|---|---:|---|---|---:|---:|
| FullKV | 6 / 300 | All prompt positions | Full access in all 36 layers | — | 35 |
| SnapKV | 12 / 600 | 1,920 | 1,888 voted positions + 32 protected, fixed per query head in all 36 layers, window 32 and pooling kernel 5 | 2,047 | 216 |
| Quest | 10 / 500 | 1,905–1,920 | Per-page key extrema, 8 or 16 tokens per page, 34 sparse layers and 2 separately counted dense layers. Dynamic reselects per step. Frozen retains the first page set. | 2,046 | 105 |

Across 70,687 generated steps, budget checks found zero violations. Peak allocated memory was 35.20 GiB. The two dense Quest layers can see full context, so sparse-head coverage describes only one part of the model's access. Full target coverage averages equally over labeled target spans in an item and counts the fraction of sparse layer/head pairs that see each span in full. Distractor exposure is the fraction of visible prompt positions marked as distractors. Across-step metrics average steps within item first. Longer answers can encounter different later queries. The measured timings characterize this masked implementation and its instrumentation.

**Decision boundary.** The +36 multikey-3 difference crosses the predeclared +10-point development trigger for optional E4. E4 still requires author approval. The sealed confirmation manifest covers three tasks and 450 fresh identities shared across the five primary tests. This report uses development data exclusively. Confirmation, E4 and P1/P2 have no results in this report. [Decision record](../../docs/design/decisions.md) · [Frozen study plan](../../docs/design/FINAL_PROJECT_PLAN.md)

## Appendix B. Post-result amendment to E0 qualification

The original strict rule failed one SnapKV mask/physical comparison on multikey-3, subset position 0, source index 118763. At generated token 88, the reference top-two margin equaled the maximum logit deviation (0.5). Selected original positions matched and both official scores were 0. After seeing that result, the authors accepted equality as a numerical tie flip, on the rationale that 0.5 was the BF16 spacing at the relevant magnitude. The saved trace records the margin and deviation but not the absolute candidate logits needed to verify that spacing independently.

A CPU replay of the decision logic reproduced all four original verdicts, then changed only this one pair. Under the amended rule all four qualification tasks passed, with five tie flips, seven pair-steps exceeding a warning threshold, zero paired position-ID differences and zero budget violations. The largest single-step absolute logit deviation was 5.117; the largest vocabulary-mean deviation was 0.829. The mask implementation was then used consistently within each sparse development contrast. The original Slurm failure and its amended adjudication remain linked. [E0 evidence and timing](../../provenance/runs/notes/matched-h100-20261209.md) · [Original multikey-3 qualification output](../../artifacts/e0-matched-20261208c-niah_multikey_3/qualification.json)
