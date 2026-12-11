# Experimental design and workspace guide

DS-GA 1011 · December 8, 2026 · Author submission due December 14

## Research design

The team reproduced the RULER_50 baselines under their native protocols. Methods describes those reproductions, and the first Results section and Figure 1 present the measurements. On 128K multikey-3, SnapKV scored 4, Quest p8 scored 48, and Quest p16 scored 8. E3 asks whether the direction and magnitude of the 40-point Quest gap persist under matched replay. The gold-mask and reprefill diagnostic motivates E5's intervention on missing evidence. [Native baseline scores](results/ruler_baselines/scores_by_task_length.csv) · [Technical audit, A1 and E13](docs/KV_SELECTION_AUDIT.md)

The original proposal asks whether a model can access relevant evidence under a KV budget. To address the professor's feedback, the study pairs observations from the baselines with controlled tests. Each changes a selection decision and measures both evidence visibility and the answer on the same example. FullKV provides a reference and gold replacement provides an intervention. A null score difference can still show that a change in visibility failed to rescue an answer. [Course instructions, pp. 1 and 3](docs/course/project_instruction.pdf) · [Proposal, p. 1](docs/course/yc7009_Proposal.pdf) · [Feedback](docs/course/PROFESSOR_FEEDBACK.md)

Interpret policy → visibility → answer as a mechanism hypothesis. Dense prefill can encode information from other positions in retained KV states. A paired intervention estimates the effect of that specific policy on the tested examples. E5 estimates the effect of restoring explicit evidence under a fixed replacement rule. Attributing a fraction of all errors to visibility would require additional causal assumptions. [Study design](protocol/FINAL_PROJECT_PLAN.md) · [Audit, B6 and E12–E13](docs/KV_SELECTION_AUDIT.md)

## Decisions to settle before matched comparisons

The [frozen plan](protocol/FINAL_PROJECT_PLAN.md) defines the arms. The authors adopted the 128-position generation reserve and the exact SnapKV split of 1,888 voted plus 32 protected positions on December 8. The authors approved the post-pilot qualification tolerances and a common mask application for sparse experimental arms. The table records the implementation recommendations at handoff. [Dated decisions](protocol/decisions.md)

| Experiment | Recommendation |
|---|---|
| E0. Budget and replay | Use a common reserve of 128 generated positions across the six development tasks. This leaves at most 1,920 prompt positions per sparse layer/query head including protected suffix and mandatory tail positions. Count distinct valid positions and record partial-page underfill, actual generated KV, and Quest's two dense layers separately. Crop and replay the same final token at its original position for FullKV, physical SnapKV and masked SnapKV. Check all-visible replay, per-head IDs, cache lengths, logit deltas, first tokens, answers and official scores. Fix tolerances and permitted prediction differences before scoring. Six reduced-size CPU steps had matching argmaxes. The B=2048 CPU attempt ended before producing logits, so production-size parity remains open. Check Quest mask/gather on identical pages and prefixes as well. [Audit A1–A5](docs/KV_SELECTION_AUDIT.md) |
| E1. Scoring signal | Correct/Blind measures the benefit of supplying the question. Correct/Mismatched tests whether a distractor key redirects selection. In NIAH, replace the key in both suffix locations. For CWE, neutralize the generic instruction. For QA-1, neutralize question content. Only selected positions pass from the scoring branch into generation with the true dense prompt. Match eligibility, protection, effective observation window, suffix length and generation-prompt hash. Predefine donor eligibility, exclusions and any replacements. Compare the same eligible items across arms. Distinguish distractor-only from mixed true/distractor outputs. [Audit A2 and B7](docs/KV_SELECTION_AUDIT.md) |
| E2. Refresh timing | Take the first selection at final-token replay. Freeze the historical prompt pages or refresh within the same prompt quota. Expose generated KV and mandatory tail positions in both arms. Count actual refresh opportunities and determine whether a missed value first became accessible before its first output. Compute evidence coverage on prompt positions and report dense layers separately. Compare exact overlap on common prefixes in paired execution or replay. After generation diverges, the queries also differ. QA-1 is the exploratory short-answer contrast. [Audit A3–A4 and E12](docs/KV_SELECTION_AUDIT.md) |
| E3/E4. Page size and ranking | Single-3 differs from multikey-3 in key type as well as distractor density, and both Quest configurations scored 100 on single-3 under their native protocols. Estimate page-size effects within each task. Predeclare a development-set trigger for E4. E4 requires a p8 advantage of at least 10 RULER points on multikey-3 after E0 and explicit author approval. If authorized, compare extrema and exhaustive exact ranking at both page sizes on the same examples. Inspect disagreements in selected pages. Candidate-restricted reranking answers a different question. [Audit A3 and E12–E13](docs/KV_SELECTION_AUDIT.md) |
| E5. Denominators | Remove identical non-gold positions per layer/head and insert equal numbers of unseen tokens where feasible. Record no missing evidence, infeasible requests, partial restoration and complete restoration. Use full UUID-value visibility as the suggested primary span definition and report key-plus-value coverage separately. On fresh items report Gold-only wins, Random-only wins, the net difference and remaining errors with full visibility. Estimate the rescue fraction among Original errors on the three-arm development panel. Confirming that fraction would require adding a fresh Original arm in advance. Check document lengths and exchangeable slots before optional QA-1 replacement. [Frozen E5 design](protocol/FINAL_PROJECT_PLAN.md) · [Audit B6 and E12](docs/KV_SELECTION_AUDIT.md) |
| Statistics | E1–E3 have exploratory contrasts and E5 has a matched replacement control. A small effect, an uncertain effect and a reversed effect have different interpretations. Name the primary endpoint for each of the five tests, preferably official item score. Use exact McNemar for binary outcomes. For partial credit, a proposed two-sided paired permutation test supplies a p-value for Holm correction under the stated exchangeability assumption. Use 10,000 paired item-bootstrap draws for difference intervals. Report development and confirmation separately. Set random seeds and within-item aggregation before opening fresh outcomes. Treat evidence measures and transfer cells as mechanism analyses or exploratory results. [Audit C8–C9](docs/KV_SELECTION_AUDIT.md) |

## Matched-replay run matrix

The authors restored the frozen six-task matrix after reviewing the pilot. The earlier five-task plan and its reversal are recorded in the [dated decisions](protocol/decisions.md).

At 128K, every development task has three anchors: all-visible FullKV replay, SnapKV Correct and Quest p8 Dynamic. Share an anchor only when candidate positions, budget, application and initialization match. Physical SnapKV parity checks in E0 are additional to this single-seed matrix.

| Task | Development arms in addition to the three anchors | Development arms | Fresh arms, 150 examples each |
|---|---|---:|---|
| niah_multikey_2 | Snap Blind and Mismatched | 5 | Snap Correct, Blind and Mismatched |
| niah_multivalue | Quest Frozen | 4 | Quest Dynamic and Frozen |
| niah_multikey_3 | Quest p16, Snap Gold and Random | 6 | Quest p8 and p16, Snap Gold and Random |
| niah_single_3 | Quest p16 | 4 | — |
| cwe | Snap Blind | 4 | — |
| qa_1 | Snap Blind and Quest Frozen | 5 | — |
| **Total** | **Six development tasks, three confirmation tasks** | **28 × 50 = 1,400** | **9 × 150 = 1,350** |

Using the recorded native single-GPU wall time per 50 examples at 128K yields **9.73 GPU-hours for development and 8.19 for confirmation**. These estimates exclude physical parity checks, instrumentation, extra seeds, conditional E4, P1/P2 and queue time. Measure short- and long-answer cases with the new masks, scoring branches and logging in E0 before budgeting the full panel. Give the five primary comparisons, official evaluation and writing priority over optional arms. [Timing inputs](provenance/upstream.json) · [Audit D10 and source T](docs/KV_SELECTION_AUDIT.md)

## Repository layout

Choose the experiment directory by the question being tested. Keep compact outputs under the same topic in `results/`. Record measured, planned or conditional status with each comparison. E0 is a shared protocol check for the matched comparisons.

| Path | Contents |
|---|---|
| [experiments/ruler_baselines/](experiments/ruler_baselines/), [results/ruler_baselines/](results/ruler_baselines/) | The native inference and scoring launcher, paired predictions and Figure 1 scores. |
| [experiments/snapkv/](experiments/snapkv/), [experiments/quest/](experiments/quest/), [experiments/gold_evidence/](experiments/gold_evidence/) | Place the E1 scoring-suffix settings with SnapKV, E2 refresh and E3/E4 page settings with Quest, and E5 matched replacement with the gold diagnostic. Store completed diagnostic measurements in [results/gold_evidence/](results/gold_evidence/). |
| [docs/course/](docs/course/) | Original assignment and proposal PDFs and the professor's feedback |
| [protocol/FINAL_PROJECT_PLAN.md](protocol/FINAL_PROJECT_PLAN.md) | Frozen experimental scope. Record adopted decisions, dates, rationale and affected runs in [decisions.md](protocol/decisions.md). |
| [src/native/](src/native/), [provenance/](provenance/) | Pinned implementations, original protocol snapshot, effective run settings, versions and checksums. [Reproduction guide](docs/REPRODUCTION.md) |
| `src/kv_selection/`, `tests/` (planned) | Shared replay, visibility, evidence labels, statistics and their tests, including E0. Method-specific arm settings live with the experiment that uses them. |
| `manifests/` | Development and confirmation IDs keyed by task, length, source position/index and hash. Add normalized question hashes for QA. Check exposure before sealing the fresh split. |
| `runs/registry.tsv`, `runs/notes/` | Run ID, experiment/arm, split, configuration and manifest hashes, code revision, seed, status, output location, evaluation status and short notes. A shared anchor has a single run ID. |
| `artifacts/` | Raw native outputs live in `ruler_baselines/<method>/<run_id>/`. Give each matched run its own `<run_id>/` with predictions, statistics, evaluation and logs. Register its path and retained file checksums. |
| [analysis/](analysis/), `report/` (planned) | Scoring and plotting code reads the compact records in `results/<topic>/`. Place publication figures and tables in `report/` as they are produced. The authors own the manuscript and submission PDF. |

## Dependencies and provenance

1. Pin `VenusChen928/kv-compress-baselines` at `6ea19a630660f57e2ecea036857adc89d2497b43`. If the working tree advances, resolve code against a read-only checkout of that commit. Keep local paths in `.local/` and resolve benchmark files, weights, container and saved run products separately. [Source manifest](provenance/upstream.json)
2. Resolve native module paths under `src/native/`. Use `RULER/pred_pipeline/` for prompts, identity and decoding settings, `snapkv/common/policy.py` for SnapKV voting and pooling, and `quest/common/{metadata,page_policy,prompt_partition}.py` for Quest page estimates and prompt partitioning. Use the QA/CWE label logic in `context_routing/oracle_ceiling/common/evidence.py` and the gold-mask crop/replay sequence. Implement per-head visibility, NIAH needle/distractor labels and their statistics in the shared matched-replay code. [Implementation audit](docs/KV_SELECTION_AUDIT.md)
3. Link Figure 1 to its task/length records, source ranges and checksums. Each native task summary pools all six lengths. Record the model, tokenizer, environment and input hashes available for each run. Document missing raw inputs and identify the verified inputs used for the result. [Baseline records](protocol/BENCHMARK_AND_SCORING.md)
4. The container resets PYTHONPATH and changes to `PROJECT_DIR`. The native launcher sets this to the bundled source directory and passes explicit data, results and output paths. Use the same container for matched comparisons with absolute paths to the study programs and outputs. [Native launcher](experiments/ruler_baselines/run.sh) · [Official evaluation entry point](src/native/RULER/evaluation/run_eval.sh)

## From a prediction to a report figure

For F3, trace each point through the analysis script to the registered Dynamic and Frozen runs, their split and configuration, the same source example, the observed token sequence, its access statistics and official score. F1 presents the RULER baseline results. Label F2–F5 by development (50) or confirmation (150). Use one table for the five prespecified tests and retain denominators, exclusions, truncated generations and missing labels.

The schedule for the remaining comparisons is December 8 for E0 and runner checks, December 9 for development and quality checks, December 10 for the analysis freeze and the authors’ decision on fresh confirmation, and December 11 for figures and paired error analysis. The authors reserve December 12–14 for writing. Formal mechanism runs depend on E0 qualification. If space is tight, combine F2/F3 or F4/F5 into multi-panel figures and present T2 in the discussion. [Report plan](protocol/FINAL_PROJECT_PLAN.md)

## December 10 approved follow-up matrix

The confirmation cohort uses the fixed-position identities in `manifests/fixed150-128k/`. Three chunks of 50 items per task and arm keep each element within the reviewed 120-minute allocation. Use the original 128K development settings. The exploratory QA restoration comparison uses the original 50 development items and reuses Snap Correct index 16. E4 is closed. The 28-cell development panel above remains the historical run matrix.

| Array indices | Task at 131072 | Arm, one block of three chunks per confirmation arm |
|---|---|---|
| 0–8 | multikey-2 | Snap Correct, Blind, Mismatched |
| 9–14 | multivalue | Quest Dynamic, Frozen |
| 15–26 | multikey-3 | Quest p8, p16, Snap Gold, Random |
| 27–28 | QA-1 development | Snap Gold, Random, 50 each |

Nine confirmation cells use 1,350 generations and an estimated 13.31 H100-hours. Scaling the 50-item QA Snap anchor gives another 0.65 H100-hours for two exploratory cells, before variation in output length and exchange cost. The total forecast is 13.95 H100-hours. Submit as one independent array at concurrency ten only after the split, analysis freeze and QA fit checks pass. No other GPU arm is authorized by this decision.

## December 11 final prefix comparisons

All four cells use the 50 RULER_50 development items at 128K under matched replay. The historical control's item runtimes give a forecast of 1.87 H100-hours, before model loading, hash checks and official scoring. Four simultaneous elements have a two-hour limit each. [Dated intervention rules](protocol/decisions.md)

| Array index | Task | New arm | Historical reference for the swap | Reference generation minutes |
|---:|---|---|---|---:|
| 0 | qa_1 | G+Snap with complete prefix | Document Gold | 19.3 |
| 1 | niah_multikey_3 | G+Snap with complete prefix | Whole-needle Gold | 35.9 |
| 2 | niah_single_3 | Snap Correct with complete prefix | Snap Correct | 21.8 |
| 3 | niah_multikey_3 | Snap Correct with complete prefix | Snap Correct | 34.9 |

## December 11 registered E5 correction

| Index | Task at 128K | Split | Arm | Subset positions |
|---:|---|---|---|---|
| 0–1 | niah_multikey_3 | RULER_50 development | value Gold, Random | 0–49 each |
| 2–4 | niah_multikey_3 | sealed fixed150 confirmation | value Gold | 0–49, 50–99, 100–149 |
| 5–7 | niah_multikey_3 | sealed fixed150 confirmation | Random | 0–49, 50–99, 100–149 |
| 8 | niah_multikey_3 | RULER_50 development | whole-needle Gold, nested | 0–49 |
| 9 | qa_1 | RULER_50 development | document Gold | 0–49 |

The ten parent allocations took 2,184, 2,202, 2,335, 2,205, 2,182, 2,998, 2,287, 2,289, 2,236 and 1,228 seconds. The estimate is 6.15 H100-hours and about 50 minutes with immediate ten-GPU availability, before changes in output length or additional instrumentation. Each element requests one H100 for up to two hours. The array cap is ten with no dependencies. [Decision](protocol/decisions.md) · [Runner](experiments/gold_evidence/correction/worker.py)
