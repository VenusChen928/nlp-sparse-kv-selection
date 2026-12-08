# Phase 2 design review and workspace plan

DS-GA 1011 · December 8, 2026 · Author submission due December 14

## Research design

**Phase 1 is complete.** The team reproduced the RULER_50 baselines under their native protocols. Methods describes those reproductions, and the first Results section and Figure 1 present the measurements. On 128K multikey-3, SnapKV scored 4, Quest p8 scored 48, and Quest p16 scored 8. E3 asks whether the direction and magnitude of the 40-point Quest gap persist under matched replay. The gold-mask and reprefill diagnostic motivates E5's intervention on missing evidence. [Phase 1 scores](analysis/tables/phase1_ruler50_by_task_length.csv) · [Technical audit, A1 and E13](docs/history/KV_SELECTION_AUDIT.md)

The original proposal asks whether a model can access relevant evidence under a KV budget. Phase 2 turns the professor's feedback into paired tests. Each changes a selection decision and measures both evidence visibility and the answer on the same example. FullKV provides a reference and gold replacement provides an intervention. A null score difference can still show that a change in visibility failed to rescue an answer. [Course instructions, pp. 1 and 3](docs/course/project_instruction.pdf) · [Proposal, p. 1](docs/course/yc7009_Proposal.pdf) · [Feedback](docs/course/PROFESSOR_FEEDBACK.md)

Interpret policy → visibility → answer as a mechanism hypothesis. Dense prefill can encode information from other positions in retained KV states. A paired intervention estimates the effect of that specific policy on the tested examples. E5 estimates the effect of restoring explicit evidence under a fixed replacement rule. Attributing a fraction of all errors to visibility would require additional causal assumptions. [Study design](protocol/FINAL_PROJECT_PLAN.md) · [Audit, B6 and E12–E13](docs/history/KV_SELECTION_AUDIT.md)

## Decisions to settle before Phase 2 runs

The [frozen plan](protocol/FINAL_PROJECT_PLAN.md) defines the arms. The following are implementation recommendations to settle before scoring.

| Experiment | Recommendation |
|---|---|
| E0. Budget and replay | Use a common reserve of 128 generated positions across the six development tasks. This leaves at most 1,920 prompt positions per sparse layer/query head including protected suffix and mandatory tail positions. Count distinct valid positions and record partial-page underfill, actual generated KV, and Quest's two dense layers separately. Crop and replay the same final token at its original position for FullKV, physical SnapKV and masked SnapKV. Check all-visible replay, per-head IDs, cache lengths, logit deltas, first tokens, answers and official scores. Fix tolerances and permitted prediction differences before scoring. Six reduced-size CPU steps had matching argmaxes. The B=2048 CPU attempt ended before producing logits, so production-size parity remains open. Check Quest mask/gather on identical pages and prefixes as well. [Audit A1–A5](docs/history/KV_SELECTION_AUDIT.md) |
| E1. Scoring signal | Correct/Blind measures the benefit of supplying the question. Correct/Mismatched tests whether a distractor key redirects selection. In NIAH, replace the key in both suffix locations. For CWE, neutralize the generic instruction. For QA-1, neutralize question content. Only selected positions pass from the scoring branch into generation with the true dense prompt. Match eligibility, protection, effective observation window, suffix length and generation-prompt hash. Predefine donor eligibility, exclusions and any replacements. Compare the same eligible items across arms. Distinguish distractor-only from mixed true/distractor outputs. [Audit A2 and B7](docs/history/KV_SELECTION_AUDIT.md) |
| E2. Refresh timing | Take the first selection at final-token replay. Freeze the historical prompt pages or refresh within the same prompt quota. Expose generated KV and mandatory tail positions in both arms. Count actual refresh opportunities and determine whether a missed value first became accessible before its first output. Compute evidence coverage on prompt positions and report dense layers separately. Compare exact overlap on common prefixes in paired execution or replay. After generation diverges, the queries also differ. QA-1 is the exploratory short-answer contrast. [Audit A3–A4 and E12](docs/history/KV_SELECTION_AUDIT.md) |
| E3/E4. Page size and ranking | Single-3 differs from multikey-3 in key type as well as distractor density, and both Quest configurations scored 100 on single-3 in Phase 1. Estimate page-size effects within each task. Predeclare a development-set trigger for E4. One proposed scheduling threshold is a p8 advantage of at least 10 RULER points on multikey-3 after E0 and budget checks. If triggered, compare extrema and exhaustive exact ranking at both page sizes on the same examples. Inspect disagreements in selected pages. Candidate-restricted reranking answers a different question. [Audit A3 and E12–E13](docs/history/KV_SELECTION_AUDIT.md) |
| E5. Denominators | Remove identical non-gold positions per layer/head and insert equal numbers of unseen tokens where feasible. Record no missing evidence, infeasible requests, partial restoration and complete restoration. Use full UUID-value visibility as the suggested primary span definition and report key-plus-value coverage separately. On fresh items report Gold-only wins, Random-only wins, the net difference and remaining errors with full visibility. Estimate the rescue fraction among Original errors on the three-arm development panel. Confirming that fraction would require adding a fresh Original arm in advance. Check document lengths and exchangeable slots before optional QA-1 replacement. [Frozen E5 design](protocol/FINAL_PROJECT_PLAN.md) · [Audit B6 and E12](docs/history/KV_SELECTION_AUDIT.md) |
| Statistics | E1–E3 have exploratory contrasts and E5 has a matched replacement control. A small effect, an uncertain effect and a reversed effect have different interpretations. Name the primary endpoint for each of the five tests, preferably official item score. Use exact McNemar for binary outcomes. For partial credit, a proposed two-sided paired permutation test supplies a p-value for Holm correction under the stated exchangeability assumption. Use 10,000 paired item-bootstrap draws for difference intervals. Report development and confirmation separately. Set random seeds and within-item aggregation before opening fresh outcomes. Treat evidence measures and transfer cells as mechanism analyses or exploratory results. [Audit C8–C9](docs/history/KV_SELECTION_AUDIT.md) |

## Phase 2 run matrix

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

Using the corresponding Phase 1 single-GPU wall time per 50 examples at 128K yields **9.73 GPU-hours for development and 8.19 for confirmation**. These estimates exclude physical parity checks, instrumentation, extra seeds, conditional E4, P1/P2 and queue time. Measure short- and long-answer cases with the new masks, scoring branches and logging in E0 before budgeting the full panel. Give the five primary comparisons, official evaluation and writing priority over optional arms. [Timing inputs](provenance/upstream.json) · [Audit D10 and source T](docs/history/KV_SELECTION_AUDIT.md)

## Repository layout

This project owns its analyses and new run products. The pinned source checkout supplies read-only inputs. Create the planned entries below when the corresponding work begins.

| Path | Contents |
|---|---|
| [docs/course/](docs/course/) | Original assignment and proposal PDFs and the professor's feedback |
| [protocol/FINAL_PROJECT_PLAN.md](protocol/FINAL_PROJECT_PLAN.md) | Frozen experimental scope. Record adopted decisions, dates, rationale and affected runs in [decisions.md](protocol/decisions.md). |
| [docs/history/](docs/history/) and [provenance/upstream.json](provenance/upstream.json) | Technical audit, protocol snapshot, source commit, locations and checksums for Phase 1 and supporting diagnostics |
| `experiments/` | Definitions and arm configurations in `e0_replay/`, `e1_question/`, `e2_refresh/`, `e3_pages/` and `e5_replacement/`. Add an E4 directory if triggered. |
| `src/kv_selection/`, `tests/`, `scripts/` | Shared replay, visibility, SnapKV/Quest adapters, evidence labels, logging, tests and execution/evaluation entry points |
| `manifests/` | Development and confirmation IDs keyed by task, length, source position/index and hash. Add normalized question hashes for QA. Check exposure before sealing the fresh split. |
| `runs/registry.tsv`, `runs/notes/` | Run ID, experiment/arm, split, configuration and manifest hashes, code revision, seed, status, output location, evaluation status and short notes. A shared anchor has a single run ID. |
| `artifacts/<run_id>/` | Ignored raw outputs in `pred/`, `stats/`, `eval/` and `logs/`. Record checksums and durable archive locations for retained products. |
| `analysis/`, `report/` | Analysis and plotting code, compact results in `analysis/tables/`, and final plots and tables in `report/figures/` and `report/tables/`. The authors own the manuscript and submission PDF. |

## Dependencies and provenance

1. Pin `VenusChen928/kv-compress-baselines` at `6ea19a630660f57e2ecea036857adc89d2497b43`. If the working tree advances, resolve code against a read-only checkout of that commit. Keep local paths in `.local/` and resolve benchmark files, weights, container and saved run products separately. [Source manifest](provenance/upstream.json)
2. Use `RULER/pred_pipeline/` for prompts, identity and decoding settings. Reuse SnapKV voting and pooling from `snapkv/common/policy.py` and Quest page estimates and prompt partitioning from `quest/common/{metadata,page_policy,prompt_partition}.py`. Use the QA/CWE label logic in `context_routing/oracle_ceiling/common/evidence.py` and the gold-mask crop/replay sequence. The mechanism study owns its per-head visibility, NIAH needle/distractor spans and statistics. [Implementation audit](docs/history/KV_SELECTION_AUDIT.md)
3. Link each Phase 1 figure to its task/length records, source ranges and checksums. Each native task summary pools all six lengths. Record the model, tokenizer, environment and input hashes available for each run. Document missing raw inputs and identify the verified inputs used for the result. [Phase 1 records](protocol/BENCHMARK_REUSE.md)
4. The container resets PYTHONPATH and changes to its source project directory. Add the study path inside the container. When the official evaluator needs source-relative code, launch it from the pinned code root with absolute data, result and output paths. Direct new predictions, sidecars, logs and caches to the study or its dedicated scratch space. [Container entry point](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/infra/hpc/run.sh) · [Official evaluation entry point](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/RULER/evaluation/run_eval.sh)

## From a prediction to a report figure

For F3, trace each point through the analysis script to the registered Dynamic and Frozen runs, their split and configuration, the same source example, the observed token sequence, its access statistics and official score. F1 presents Phase 1. Label F2–F5 by development (50) or confirmation (150). Use one table for the five prespecified tests and retain denominators, exclusions, truncated generations and missing labels.

The planned Phase 2 schedule is December 8 for E0 and runner checks, December 9 for development and quality checks, December 10 for the analysis freeze and fresh confirmation, and December 11 for figures and paired error analysis. The authors reserve December 12–14 for writing. Formal mechanism runs depend on E0 qualification. If space is tight, combine F2/F3 or F4/F5 into multi-panel figures and present T2 in the discussion. [Report plan](protocol/FINAL_PROJECT_PLAN.md)
