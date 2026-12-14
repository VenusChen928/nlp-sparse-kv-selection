# Matched replay alignment · December 8, 2026

The restored development matrix has six tasks and 28 cells of 50. E0 covers five diagnostic tasks at two to three items per cell. The first H100 run is an unscored smoke test. The authors adopted the post-smoke qualification rules recorded below. Formal development depends on separate author approval of the E0 report. P1 and P2 are outside the approved panel. All fresh-150 entries below are conditional on analysis freeze and the authors' December 10 decision. [Frozen design and amendment](../docs/design/FINAL_PROJECT_PLAN.md) · [Decision record](../docs/design/decisions.md) · [Current matrix](../archive/WORKSPACE_PLAN.md#matched-replay-run-matrix)

## Shared contract

Pair on identical prepared RULER_50 subset positions, input hashes, canonical prompt token IDs and references. Use the checkpoint and tokenizer pinned together in provenance/model.sha256. Each task reads its own 131072.jsonl. Length denotes the prepared cell. Log the actual tokenized length. Build the true prompt with build_ruler_prompt and keep the complete answer prefix. Greedy decode to EOS or the official task cap. For authorized scored panels, score each continuation with the pinned NVIDIA/RULER postprocessing and metric. Record item identity, protocol, code revision, configuration and input hashes before interpreting outcomes. [Benchmark and scoring](../docs/design/BENCHMARK_AND_SCORING.md) · [Implementation audit](../docs/design/KV_SELECTION_AUDIT.md)

The following machine-readable fields are compared with every E0 resolved configuration. Task-specific jobs select one of the listed tasks and its associated arms. Arm names below identify E0 diagnostics within a paired task run.

```json
{
  "experiment": "E0 smoke", "protocol": "unified_replay", "split": "RULER_50_development",
  "tasks": ["niah_multikey_2","niah_multikey_3","niah_multivalue","cwe","qa_1"],
  "length": 131072, "item_positions": [0,1], "label_positions": [0,1,2,3,4],
  "model": "Qwen3-4B-Instruct-2507", "dtype": "bfloat16", "decoding": "greedy",
  "seed": 42, "prompt_mode": "chat_with_answer_prefix",
  "caps": {"niah_multikey_2":128,"niah_multikey_3":128,"niah_multivalue":128,"cwe":120,"qa_1":32},
  "budget": 2048, "reserve": 128, "prompt_limit": 1920,
  "question_scaffold": "dense", "replay": "crop_one_replay_last", "rope": "original",
  "snap_window": 32, "snap_kernel": 5, "snap_pool": "avgpool", "snap_selection": "per_query_head",
  "quest_estimator": "extrema", "quest_default_page": 8, "quest_dense_layers": [0,1],
  "score": "disabled", "formal_tolerances": null, "snap_voted": 1888, "snap_protected": 32, "generation_prompt": "true_prompt_ids_sha256",
  "common_arms": ["dense_reference","all_visible","snap_correct","snap_physical","quest8","quest_mask"],
  "extra_arms": {"niah_multikey_2":["snap_blind","snap_mismatched","needle_present","needle_removed"],"niah_multikey_3":["quest16","snap_gold","snap_random","needle_present","needle_removed"],"niah_multivalue":["quest_frozen","needle_present","needle_removed"],"cwe":["snap_blind"],"qa_1":["snap_blind","quest_frozen"]}
}
```

All sparse arms process the true context, question and scaffold densely for generation. Remove the dense copy of the final token, replay that token at its original RoPE position, and append each generated KV exactly once. Per sparse layer and query head, count unique real prompt positions, including mandatory/protected ones. Expose all generated positions within the common reserve. Compare counts at common step indices. Report Quest layers 0 and 1 separately.

SnapKV scores the last 32 causal observations with native per-query-head voting and kernel-5 average pooling. Candidates end at the earlier of the question boundary and the last 32 tokens. Vote for 1,888 eligible positions and protect exactly the final 32. The earlier shared-prefix cut controls suffix scoring only. Between candidate end and protected start, any intervening question tokens remain dense during prefill and ineligible for sparse selection. Candidate eligibility and protected IDs are identical between arms. Quest ranks absolute, zero-origin complete historical pages by native extrema, per query head. For exact p8/p16 occupancy matching, reserve the prompt portion of the final aligned 16-token block in every Quest arm (this contains the compulsory last page at both sizes). Spend the remaining quota in multiples of 16 valid prompt positions. Log unused slots, retain the common tail, and expose generated positions separately at every step. Fixed quotas, identical candidate token domains and this common mandatory tail permit p8 anchor reuse across E2/E3. [SnapKV policy](../baselines/snapkv/common/policy.py) · [Quest extrema and gather](../baselines/quest/common/metadata.py) · [Question boundaries](../baselines/quest/common/prompt_partition.py)

## E0 · Does the implementation qualify for the controlled comparisons?

| Pair or check | Single change and fixed controls | Endpoint and diagnostics |
|---|---|---|
| FullKV dense reference / all-visible replay | Source of first logits. Same true prompt, dense visibility, absolute positions and decode. | Greedy token IDs through stop, including first token. Log margins and logits on common prefixes. |
| Needle present / removed | Explicit target visibility. Same prompt, budget, protected positions, filler order and number of exchanged positions. NIAH only. | First-token or answer change on at least one predetermined NIAH item. Record unchanged items too. |
| Snap physical / mask | Application of identical per-head selection at production B=2048. | Selected IDs, actual cache lengths, logits, greedy answers and official item scores. |
| Quest gather / mask | Apply the same selected pages on the same prefixes with two backends. | Position IDs, logits, greedy answers and official item scores. |
| Arm instrumentation | Two items per applicable arm per task. Five label audits per task. | Per-step budget and dense-layer accounting, suffix isolation, full-span visibility, cost with logging. Also exercise each planned arm type at smoke scale. |

The original smoke specification selected prepared rows 0 and 1 at 131072. The qualification roster below replaces those row choices. Decode rows 0–4 for label inspection. Keep any label or suffix failure against its original item. For SnapKV Blind use a neutral key absent from the context, matched after rendering, or neutralize the QA/CWE question-specific scoring content. Use the first eligible in-context distractor in textual order for Mismatched on multikey-2. Require a distinct key and value, exact token length, identical context prefix IDs and replacement in both NIAH suffix locations. Decode from the true prompt for every arm.

**Smoke observations.** Compare first tokens and decoded answers, common-prefix per-step maximum and mean absolute logit differences, selected positions and needle-removal correctness. Log observed values and disagreements. The later qualification amendment adopts the post-smoke warning and tie-flip rules. Official scoring begins after that decision. The E1 suffix arms in this pilot are runner checks.

## E1 · Does supplying the right question improve SnapKV selection?

| Field | Specification |
|---|---|
| Arms and single change | Correct / Blind / Mismatched on multikey-2. Only the private scoring suffix changes. Correct / Blind on cwe (contrast) and qa_1 (transfer). |
| Held identical | Shared contract, candidate and protected IDs, observation window, scoring/pooling, effective suffix length, budget/reserve, true prompt hash and decode. Page size and page estimator do not apply. Only selections pass into generation. |
| Samples | 131072, paired development n=50 per cell. Fresh n=150 on multikey-2 for the two primary pairs after analysis freeze. |
| Endpoint and mechanism | Paired official item score. Target and donor span completeness, token coverage, distractor-only and mixed answers, rescues/regressions. |
| Phase 1 reuse | Native SnapKV predictions and scores show the starting performance (30 on multikey-2). Correct is the unified anchor. Blind and Mismatched are new scoring interventions. |

## E2 · Does refreshing historical pages during generation recover missed evidence?

| Field | Specification |
|---|---|
| Arms and single change | Quest p8 Dynamic / Frozen. Refresh historical pages per step or keep the first selection. |
| Held identical | Shared contract, prompt candidates, mandatory tail, budget/reserve, extrema, p8, first selection and logits, generated KV, mask backend and true prompt. |
| Samples | 131072, paired development n=50 on niah_multivalue (primary) and qa_1 (contrast). CWE is optional P1. Fresh n=150 on multivalue only. |
| Endpoint and mechanism | Paired official item score. For each of four values log first access vs first output, later acquisition, refresh opportunities, page overlap on identical prefixes and cap hits. |
| Phase 1 reuse | Native Quest p8 scores and predictions supply task-level context. Dynamic is the unified anchor. Frozen fixes historical pages under the same quota. |

## E3 · Does page size change which evidence fits the budget?

| Field | Specification |
|---|---|
| Arms and single change | Quest Dynamic p8 / p16. Only page size changes. |
| Held identical | Shared contract, candidate token domain, protected and mandatory IDs, realized prompt occupancy, reserve, extrema ranking, refresh, mask application, dense layers, true prompt and decoding. |
| Samples | 131072, paired development n=50 on niah_multikey_3 (primary) and niah_single_3 (contrast). Fresh n=150 on multikey-3 only if the authors authorize confirmation. |
| Endpoint and mechanism | Paired official item score, full UUID-value span completeness, distractor exposure and partial-page underfill. |
| Phase 1 reuse | Native p8/p16 scored 48/8 on multikey-3 and 100/100 on single-3. Native SnapKV scored 4 on both tasks. Use those records directly. The p16 matched run tests page size with a replayed first token, common mandatory positions and a generation reserve. |

## E5 · Can restoring missing evidence rescue an answer?

| Field | Specification |
|---|---|
| Arms and single change | Snap Original (shared Correct anchor), Random replacement, Gold replacement. In the primary pair only the identity of inserted tokens changes. |
| Held identical | Shared contract, original selection, eligibility and protected IDs, budget/reserve, identical evicted non-gold positions, matched insertion count by layer/head, kernel/window, prompt and generation. Exclude already visible and gold tokens from random donors. |
| Samples | 131072, paired development n=50 on niah_multikey_3. QA-1 is optional P1 subject to document feasibility. Fresh n=150 on multikey-3 for Gold/Random. |
| Endpoint and mechanism | Paired official item score. Record both win directions, remaining errors with full target visibility, no missing evidence, infeasible/partial restoration, and rescues among development Original errors. |
| Phase 1 reuse | Native SnapKV scored 4 on multikey-3. The gold-mask/reprefill diagnostic motivates this exchange. Its stored outcomes and evidence logic provide provenance. Fixed-budget Gold and Random are new interventions. |

For visibility, measure the fraction of sparse (layer, query-head) pairs that individually see the entire target span. Compute mean token coverage and per-layer distributions on the same pairs. Report the union across pairs separately. Use the complete value for UUIDs, each of the four values for multivalue, each labeled occurrence for CWE and the gold document for QA. Aggregate multiple spans equally within an item. The five confirmatory tests comprise the two E1 pairs, E2, E3 and E5, with Holm across those five. All development and contrast outcomes are exploratory.

The matched matrix reuses three anchors per task wherever configurations agree. The stored FullKV, Random, StreamingLLM, SnapKV, Quest p8/p16 native outputs already supply Methods, Results and F1. No Phase 1 run is scheduled for repetition. FullKV all-visible, Snap Correct and Quest p8 Dynamic establish the new replay boundary; the dense reference and backend checks are two-item E0 diagnostics. [Native measurements](../results/ruler_baselines/scores_by_task_length.csv) · [Gold diagnostic](../results/gold_evidence/oracle_summary.md)

## HPC submission and review

Before any sbatch call, send the authors a short configuration report in Chinese with the GPU and Slurm resources, exact task/index mapping, item positions, arms, prompt/budget settings, time limit, run IDs and output locations. Keep the full resolved JSON and spec diff available for inspection. Wait for confirmation of that submission. Follow the pinned 128K native launcher convention of one H100, eight CPUs and 128 GiB host memory per task, using h100_tandon and <slurm-account>. For E0 propose two hours per element. Use one pilot element on multikey-2 (two items), followed by a separately reviewed four-task array with concurrency two. Each element writes its own predictions, evaluator output and status. Log the array job ID, task index and Slurm job ID. This operational correction follows five H200 requests cancelled while pending. [SnapKV native worker](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/snapkv/fixed2048/slurm/run_ruler_task_h100.sbatch) · [Quest p8 native worker](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/quest/fixed2048/full_prefill/page8/slurm/run_ruler_task_h100.sbatch)

## Panel cross-check

The E0 array indices are 0 multikey-2, 1 multikey-3, 2 multivalue, 3 CWE and 4 QA-1. The current pilot uses index 0. The next E0 request includes index 4 for short answers and index 2 or 3 for longer answers, with per-item H100 wall seconds and peak allocated/reserved GiB. The five-task E0 list qualifies mechanisms and estimates cost. The n=50 development matrix also includes single-3. Its 18 anchors and ten additional cells total 28. E3 uses multikey-3 and single-3. CWE has one non-anchor arm, Snap Blind. New frozen arms, tasks and contrasts require prior author confirmation and a dated amendment. [Current matrix](../archive/WORKSPACE_PLAN.md#matched-replay-run-matrix)

## Qualification configuration · December 8

For qualification use the shared E0 contract above, replacing the smoke fields with the overrides below. The worker derives the task's source positions from this block, takes the union with label rows 0–4 for auditing, and verifies the hashes of all selected inputs. The array retains the original E0 roster numbering. The three experimental families using Quest (Dynamic, Frozen and p16) apply masks. Quest gather reuses the reference mask pages on each common prefix. The December 9 amended margin rule includes equality at the first output difference. Store both absolute-logit warnings and tie flips separately. [Decision](../docs/design/decisions.md)

```json
{
  "experiment": "E0 qualification",
  "score": "official_per_item",
  "sparse_backend": "mask",
  "common_arms": ["dense_reference","all_visible","snap_correct","snap_physical","quest8","quest_gather"],
  "qualification_positions": {"niah_multikey_3":[0,1],"niah_multivalue":[0,2],"cwe":[1,13,46],"qa_1":[0,9]},
  "formal_tolerances": {"budget_violations":0,"position_id_differences":0,"max_logit_warning":1.0,"mean_logit_warning":0.25,"allowed_first_divergence":"reference_margin_less_than_or_equal_to_step_max_abs_delta"}
}
```

Row selection uses native output token counts only. Multivalue row 2 and QA-1 row 9 reached their respective caps for all three native anchors. QA-1 row 0 took six tokens for all three. CWE row 1 reached 120 tokens with native Random KV Drop and StreamingLLM. Rows 13 and 46 cover the longest native SnapKV and FullKV/Quest p8 outputs. Report each arm's actual stopping length and cap-hit flag. Preserve EOS and the official caps. No additional item is selected after observing qualification outcomes.
