# Report v16 exhibit and number checks

Exhibit, analysis and ledger revision `03cbbc9c1573df41175e2daee50cb696991e13a7` on `report-v16`. The figures branch at `b658b1212bc3b9e697ae81d2ab78c6fe45978885` is the comparison base. The subsequent handoff commit adds this file and the exhibit provenance manifest.

## Figure 1

The six baseline configurations appear in the same order in both panels. The frozen figure registry supplies all 36 macro-averages and 24 heatmap cells. The supplemental registry binds the remaining 54 heatmap cells to their existing F1 ledger IDs, including seven Quest-8 cells. [Source CSV and line for every point and cell](../../results/posthoc/report-v16/bindings/figure-sources.csv)

![Configuration legend](../../paper/build/figures/fig_native_legend.png)

![Macro-average by length](../../paper/build/figures/fig_native_length.png)

![Scores at 128K](../../paper/build/figures/fig_native_heatmap.png)

## Paired development analyses

On QA-1, `snap_g_random` forces the opening prefix and combines the gold document with random context. `snap_g_only` retains gold, prefix and the final protected tokens. Both use the matched FullKV reference `dev-matched-20261209a-qa_1-all_visible`. On multivalue the left condition is frozen Quest-8 and the right condition is SnapKV.

Both analyses are exploratory and outside the registered five-test Holm family. Each pair uses the same 50 items at 128K. Official scores were joined to the retained source IDs, input hashes and prompt hashes. Differences and wins follow the left-minus-right ordering. The intervals resample items within pairs 10,000 times using NumPy PCG64 with seed 42 and the 2.5th and 97.5th percentiles. Binary comparisons use the exact two-sided McNemar test. Multivalue uses 10,000 two-sided paired sign flips with seed 42, including ties in the sampling array and applying the plus-one correction. [Paired item IDs, hashes, run IDs and scores](../../results/posthoc/report-v16/paired-items.csv)

| Task | Left | Right | Left score | Right score | Higher / lower / equal | Difference [95% CI] | Raw p |
|---|---|---|---:|---:|---:|---:|---:|
| qa_1 | snap_g_random | all_visible | 72.0 | 50.0 | 11/0/39 | 22.0 [12.0, 34.0] | 0.0009765625 |
| qa_1 | snap_g_only | all_visible | 72.0 | 50.0 | 11/0/39 | 22.0 [10.0, 34.0] | 0.0009765625 |
| niah_multivalue | quest_frozen | snap_correct | 37.0 | 77.5 | 3/38/9 | -40.5 [-50.0, -30.5] | 9.999000099990002e-05 |

## Baseline logging and replay budget

The six historical baseline runs contain no retained evidence-visibility measurements per head or decode step. The inventory covers all 23,400 raw case records across the six lengths, the prediction directories and their sidecars. The per-case logs include answers, predictions, scores, status, lengths, latency, memory and method-specific cache diagnostics. Examples include Random KV Drop’s dropped-window preview and Quest’s selected page count at prompt length. The official exports contain per-task predictions and references, submissions, score summaries and export manifests. [Source fields and files by run](../../results/posthoc/report-v16/baseline-inventory.json)

The repository baseline tables contain 468 task-by-method-by-length scores and 36 equally weighted task averages. Each of the 13 task prediction CSVs includes the context length, subset and pool positions, source ID, input hash, references and six official postprocessed predictions. The separate failure-analysis files contain classified answer counts and examples. The development budget values below come from the recorded mechanism summary. Confirmation values pool sparse steps from all three 50-item shards per page size. [Confirmation input runs](../../results/posthoc/report-v16/confirmation-budget.csv)

## Number audit

CSV lines count the header as line 1. JSON array indices start at zero. Baseline macro-averages use 650 item scores across 13 tasks per length. For the maximum difference, n counts the six matched lengths. For the visibility inventory, n counts runs. A flagged difference uses the unrounded source value. [Row-level audit CSV](../../results/posthoc/report-v16/bindings/observations.csv)

| Meaning | Value | n | Split | Protocol | Source file and row | Ledger ID | Expected / check |
|---|---:|---:|---|---|---|---|---|
| FullKV, 4K macro-average | 92.9208 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 2, macro_mean_ruler_score | `M00001` | 92.9208 / matches |
| FullKV, 128K macro-average | 84.4254 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 7, macro_mean_ruler_score | `M00006` | 84.4254 / matches |
| Random KV Drop, 4K macro-average | 60.6308 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 8, macro_mean_ruler_score | `M00007` | — |
| Random KV Drop, 128K macro-average | 10.5054 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 13, macro_mean_ruler_score | `M00012` | — |
| StreamingLLM, 4K macro-average | 64.8208 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 14, macro_mean_ruler_score | `M00013` | — |
| StreamingLLM, 128K macro-average | 11.3077 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 19, macro_mean_ruler_score | `M00018` | — |
| SnapKV, 4K macro-average | 92.6462 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 20, macro_mean_ruler_score | `M00019` | 92.6462 / matches |
| SnapKV, 128K macro-average | 59.3285 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 25, macro_mean_ruler_score | `M00024` | 59.3285 / matches |
| Quest-8, 4K macro-average | 92.8177 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 26, macro_mean_ruler_score | `M00025` | 92.8177 / matches |
| Quest-8, 128K macro-average | 79.9462 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 31, macro_mean_ruler_score | `M00030` | 79.9462 / matches |
| Quest-16, 4K macro-average | 92.7823 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 32, macro_mean_ruler_score | `M00031` | 92.7823 / matches |
| Quest-16, 128K macro-average | 75.1054 | 650 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), line 37, macro_mean_ruler_score | `M00036` | 75.1054 / matches |
| Maximum StreamingLLM minus Random KV Drop | 4.1900 | 6 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), lines 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, macro_mean_ruler_score, paired by context_length | `V16-max-stream-minus-random` | 4.2 / **DIFFERS** |
| Context length at maximum difference | 4096 | 6 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_length.csv`](../../results/ruler_baselines/scores_by_length.csv), lines 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, macro_mean_ruler_score, paired by context_length | `V16-max-stream-minus-random-length` | — |
| FullKV, single-3, 128K | 100.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 19, ruler_score | `M00039` | 100 / matches |
| FullKV, multikey-2, 128K | 96.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 31, ruler_score | `M00041` | 96 / matches |
| FullKV, multikey-3, 128K | 100.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 37, ruler_score | `M00042` | 100 / matches |
| FullKV, multivalue, 128K | 100.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 43, ruler_score | `M00043` | 100 / matches |
| FullKV, fwe, 128K | 83.33 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 67, ruler_score | `M00047` | — |
| Random KV Drop, fwe, 128K | 74.67 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 145, ruler_score | `M00060` | — |
| StreamingLLM, fwe, 128K | 76.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 223, ruler_score | `M00073` | — |
| SnapKV, single-3, 128K | 4.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 253, ruler_score | `M00078` | 4 / matches |
| SnapKV, multikey-2, 128K | 30.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 265, ruler_score | `M00080` | 30 / matches |
| SnapKV, multikey-3, 128K | 4.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 271, ruler_score | `M00081` | 4 / matches |
| SnapKV, multivalue, 128K | 77.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 277, ruler_score | `M00082` | 77 / matches |
| SnapKV, fwe, 128K | 62.67 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 301, ruler_score | `M00086` | — |
| Quest-8, single-3, 128K | 100.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 331, ruler_score | `M00091` | 100 / matches |
| Quest-8, multikey-2, 128K | 94.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 343, ruler_score | `M00093` | 94 / matches |
| Quest-8, multikey-3, 128K | 48.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 349, ruler_score | `M00094` | 48 / matches |
| Quest-8, multivalue, 128K | 100.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 355, ruler_score | `M00095` | 100 / matches |
| Quest-16, single-3, 128K | 100.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 409, ruler_score | `M00104` | 100 / matches |
| Quest-16, multikey-2, 128K | 92.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 421, ruler_score | `M00106` | 92 / matches |
| Quest-16, multikey-3, 128K | 8.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 427, ruler_score | `M00107` | 8 / matches |
| Quest-16, multivalue, 128K | 97.0 | 50 | RULER_50 development | baseline protocol | [`results/ruler_baselines/scores_by_task_length.csv`](../../results/ruler_baselines/scores_by_task_length.csv), line 433, ruler_score | `M00108` | 97 / matches |
| Random KV Drop, niah_multikey_2, errors | 50 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 3, errors | `N-random-errors` | 50 / matches |
| Random KV Drop, niah_multikey_2, distractor_key_value | 47 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 3, distractor_key_value | `N-random-distractor_key_value` | 47 / matches |
| StreamingLLM, niah_multikey_2, errors | 50 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 4, errors | `N-streaming-errors` | 50 / matches |
| StreamingLLM, niah_multikey_2, distractor_key_value | 46 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 4, distractor_key_value | `N-streaming-distractor_key_value` | 46 / matches |
| SnapKV, niah_multikey_2, errors | 35 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 5, errors | `N-snapkv-mk2-errors` | 35 / matches |
| SnapKV, niah_multikey_2, distractor_key_value | 0 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 5, distractor_key_value | `N-snapkv-mk2-distractor_key_value` | 0 / matches |
| SnapKV, niah_multikey_2, value_absent_from_context | 29 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 5, value_absent_from_context | `N-snapkv-mk2-value_absent` | 29 / matches |
| SnapKV, niah_multikey_3, errors | 48 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 11, errors | `N-snapkv-mk3-errors` | — |
| SnapKV, niah_multikey_3, value_absent_from_context | 48 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 11, value_absent_from_context | `N-snapkv-mk3-value_absent` | 48 / matches |
| Quest-8, niah_multikey_3, errors | 26 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 12, errors | `N-questp8-mk3-errors` | — |
| Quest-8, niah_multikey_3, value_absent_from_context | 26 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 12, value_absent_from_context | `N-questp8-mk3-value_absent` | 26 / matches |
| Quest-16, niah_multikey_3, errors | 46 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 13, errors | `N-questp16-mk3-errors` | — |
| Quest-16, niah_multikey_3, value_absent_from_context | 46 | 50 | RULER_50 development | baseline protocol | [`results/failure_analysis/counts.csv`](../../results/failure_analysis/counts.csv), line 13, value_absent_from_context | `N-questp16-mk3-value_absent` | 46 / matches |
| multikey-3, quest8, min_prompt | 1905 | 50 | RULER_50 development | matched replay | [`results/matched_development/mechanisms.json`](../../results/matched_development/mechanisms.json), cost_and_budget[8].sparse_prompt_range[0] | `V16-dev-quest8-min_prompt` | 1905 / matches |
| multikey-3, quest8, max_prompt | 1920 | 50 | RULER_50 development | matched replay | [`results/matched_development/mechanisms.json`](../../results/matched_development/mechanisms.json), cost_and_budget[8].sparse_prompt_range[1] | `V16-dev-quest8-max_prompt` | 1920 / matches |
| multikey-3, quest8, max_underfill | 15 | 50 | RULER_50 development | matched replay | [`results/matched_development/mechanisms.json`](../../results/matched_development/mechanisms.json), cost_and_budget[8].max_underfill | `V16-dev-quest8-max_underfill` | 15 / matches |
| multikey-3, quest16, min_prompt | 1905 | 50 | RULER_50 development | matched replay | [`results/matched_development/mechanisms.json`](../../results/matched_development/mechanisms.json), cost_and_budget[21].sparse_prompt_range[0] | `V16-dev-quest16-min_prompt` | 1905 / matches |
| multikey-3, quest16, max_prompt | 1920 | 50 | RULER_50 development | matched replay | [`results/matched_development/mechanisms.json`](../../results/matched_development/mechanisms.json), cost_and_budget[21].sparse_prompt_range[1] | `V16-dev-quest16-max_prompt` | 1920 / matches |
| multikey-3, quest16, max_underfill | 15 | 50 | RULER_50 development | matched replay | [`results/matched_development/mechanisms.json`](../../results/matched_development/mechanisms.json), cost_and_budget[21].max_underfill | `V16-dev-quest16-max_underfill` | 15 / matches |
| multikey-3, quest8, min_prompt | 1905 | 150 | fixed150 confirmation | matched replay | [`results/posthoc/report-v16/confirmation-budget.csv`](../../results/posthoc/report-v16/confirmation-budget.csv), line 2, min_prompt | `V16-conf-quest8-min_prompt` | — |
| multikey-3, quest8, max_prompt | 1920 | 150 | fixed150 confirmation | matched replay | [`results/posthoc/report-v16/confirmation-budget.csv`](../../results/posthoc/report-v16/confirmation-budget.csv), line 2, max_prompt | `V16-conf-quest8-max_prompt` | — |
| multikey-3, quest8, max_underfill | 15 | 150 | fixed150 confirmation | matched replay | [`results/posthoc/report-v16/confirmation-budget.csv`](../../results/posthoc/report-v16/confirmation-budget.csv), line 2, max_underfill | `V16-conf-quest8-max_underfill` | — |
| multikey-3, quest16, min_prompt | 1905 | 150 | fixed150 confirmation | matched replay | [`results/posthoc/report-v16/confirmation-budget.csv`](../../results/posthoc/report-v16/confirmation-budget.csv), line 3, min_prompt | `V16-conf-quest16-min_prompt` | — |
| multikey-3, quest16, max_prompt | 1920 | 150 | fixed150 confirmation | matched replay | [`results/posthoc/report-v16/confirmation-budget.csv`](../../results/posthoc/report-v16/confirmation-budget.csv), line 3, max_prompt | `V16-conf-quest16-max_prompt` | — |
| multikey-3, quest16, max_underfill | 15 | 150 | fixed150 confirmation | matched replay | [`results/posthoc/report-v16/confirmation-budget.csv`](../../results/posthoc/report-v16/confirmation-budget.csv), line 3, max_underfill | `V16-conf-quest16-max_underfill` | — |
| qa_1, snap_g_random minus all_visible, n | 50 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, n | `V16-snap_g_random-n` | — |
| qa_1, snap_g_random minus all_visible, left_mean | 72.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, left_mean | `V16-snap_g_random-left_mean` | — |
| qa_1, snap_g_random minus all_visible, right_mean | 50.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, right_mean | `V16-snap_g_random-right_mean` | — |
| qa_1, snap_g_random minus all_visible, wins | 11 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, wins | `V16-snap_g_random-wins` | — |
| qa_1, snap_g_random minus all_visible, losses | 0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, losses | `V16-snap_g_random-losses` | — |
| qa_1, snap_g_random minus all_visible, ties | 39 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, ties | `V16-snap_g_random-ties` | — |
| qa_1, snap_g_random minus all_visible, delta_points | 22.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, delta_points | `V16-snap_g_random-delta_points` | — |
| qa_1, snap_g_random minus all_visible, ci95_low | 12.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, ci95_low | `V16-snap_g_random-ci95_low` | — |
| qa_1, snap_g_random minus all_visible, ci95_high | 34.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, ci95_high | `V16-snap_g_random-ci95_high` | — |
| qa_1, snap_g_random minus all_visible, raw_p | 0.0009765625 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 2, raw_p | `V16-snap_g_random-raw_p` | — |
| qa_1, snap_g_only minus all_visible, n | 50 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, n | `V16-snap_g_only-n` | — |
| qa_1, snap_g_only minus all_visible, left_mean | 72.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, left_mean | `V16-snap_g_only-left_mean` | — |
| qa_1, snap_g_only minus all_visible, right_mean | 50.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, right_mean | `V16-snap_g_only-right_mean` | — |
| qa_1, snap_g_only minus all_visible, wins | 11 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, wins | `V16-snap_g_only-wins` | — |
| qa_1, snap_g_only minus all_visible, losses | 0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, losses | `V16-snap_g_only-losses` | — |
| qa_1, snap_g_only minus all_visible, ties | 39 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, ties | `V16-snap_g_only-ties` | — |
| qa_1, snap_g_only minus all_visible, delta_points | 22.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, delta_points | `V16-snap_g_only-delta_points` | — |
| qa_1, snap_g_only minus all_visible, ci95_low | 10.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, ci95_low | `V16-snap_g_only-ci95_low` | — |
| qa_1, snap_g_only minus all_visible, ci95_high | 34.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, ci95_high | `V16-snap_g_only-ci95_high` | — |
| qa_1, snap_g_only minus all_visible, raw_p | 0.0009765625 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 3, raw_p | `V16-snap_g_only-raw_p` | — |
| niah_multivalue, quest_frozen minus snap_correct, n | 50 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, n | `V16-quest_frozen-n` | — |
| niah_multivalue, quest_frozen minus snap_correct, left_mean | 37.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, left_mean | `V16-quest_frozen-left_mean` | 37 / matches |
| niah_multivalue, quest_frozen minus snap_correct, right_mean | 77.5 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, right_mean | `V16-quest_frozen-right_mean` | 77.5 / matches |
| niah_multivalue, quest_frozen minus snap_correct, wins | 3 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, wins | `V16-quest_frozen-wins` | — |
| niah_multivalue, quest_frozen minus snap_correct, losses | 38 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, losses | `V16-quest_frozen-losses` | — |
| niah_multivalue, quest_frozen minus snap_correct, ties | 9 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, ties | `V16-quest_frozen-ties` | — |
| niah_multivalue, quest_frozen minus snap_correct, delta_points | -40.5 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, delta_points | `V16-quest_frozen-delta_points` | — |
| niah_multivalue, quest_frozen minus snap_correct, ci95_low | -50.0 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, ci95_low | `V16-quest_frozen-ci95_low` | — |
| niah_multivalue, quest_frozen minus snap_correct, ci95_high | -30.5 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, ci95_high | `V16-quest_frozen-ci95_high` | — |
| niah_multivalue, quest_frozen minus snap_correct, raw_p | 9.999000099990002e-05 | 50 | RULER_50 development | matched replay | [`results/posthoc/report-v16/paired.csv`](../../results/posthoc/report-v16/paired.csv), line 4, raw_p | `V16-quest_frozen-raw_p` | — |
| Baseline runs with retained per-head or per-step evidence visibility | 0 | 6 | RULER_50 development | baseline protocol | [`results/posthoc/report-v16/baseline-inventory.json`](../../results/posthoc/report-v16/baseline-inventory.json), [0..5].evidence_visibility_fields and other_sidecars | `V16-baseline-visibility-runs` | — |

The exact maximum is 4.1900 points at 4,096 tokens, which rounds to the draft’s 4.2 points.

## CPU checks

### check_values.py

```text
Verified 312 plotted quantities in 14 panels, 12 table ledgers and 9 v2 panel bindings.
Appendix B: 468 native task scores and 36 macro-averages.
Report v16: 90 ledger-bound observations and 114 Figure 1 source rows verified.
```

### make check

```text
Verified 312 plotted quantities in 14 panels, 12 table ledgers and 9 v2 panel bindings.
Appendix B: 468 native task scores and 36 macro-averages.
Report v16: 90 ledger-bound observations and 114 Figure 1 source rows verified.
18 PDFs: design dimensions verified (1.8, 2.7 or 5.5 in wide); embedded Liberation Sans TrueType.
preview.pdf: rendered terminology passed
preview.pdf: 18 LaTeX placements at design size.
preview_v2.pdf: 18 LaTeX placements at design size.
No overfull boxes, oversized floats or undefined references.
```

### Table numeric-token comparison

The comparison uses every generated tabular fragment. It normalizes the two Quest spellings, treats RQ identifiers as labels, and excludes the two new prose group rows with their LaTeX span arguments. All table value ledgers are also compared byte for byte.

```text
tab_anchors.tex: 142 tokens, 0 changes
tab_composition.tex: 79 tokens, 0 changes
tab_composition_cont2.tex: 58 tokens, 0 changes
tab_confirmation_sampling.tex: 41 tokens, 0 changes
tab_design.tex: 26 tokens, 0 changes
tab_e5_versions.tex: 48 tokens, 0 changes
tab_elements.tex: 7 tokens, 0 changes
tab_experiments.tex: 29 tokens, 0 changes
tab_experiments_cont2.tex: 28 tokens, 0 changes
tab_native_full.tex: 193 tokens, 0 changes
tab_native_full_cont2.tex: 192 tokens, 0 changes
tab_native_full_cont3.tex: 194 tokens, 0 changes
tab_oracle_budget.tex: 40 tokens, 0 changes
tab_primary.tex: 115 tokens, 0 changes
tab_resources.tex: 30 tokens, 0 changes
tab_resources_cont2.tex: 93 tokens, 0 changes
tab_resources_cont3.tex: 69 tokens, 0 changes
tab_rq3.tex: 50 tokens, 0 changes
18 .tex files verified.
12 .values.csv files verified.
1434 numeric tokens checked; 0 changes across all tables.
```

## Overleaf assets

Upload [paper/overleaf.zip](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/paper/overleaf.zip) for the full package. For a manual update, copy [main.tex](https://github.com/VenusChen928/nlp-sparse-kv-selection/blob/0e3e09fda7ec3f3c64d4dbaff67b586d6377a564/paper/overleaf/main.tex) and [figure_blocks.tex](../../paper/figure_blocks.tex) with the exhibits below. The experiments table is Table 2 and the registered comparisons are Table 3. The appendix tables retain their existing labels and method-block orientation. [Exhibit inputs and hashes](../../results/posthoc/report-v16/exhibits/provenance.json)

| Repository path | Upload path |
|---|---|
| [`paper/build/figures/fig_native_heatmap.pdf`](../../paper/build/figures/fig_native_heatmap.pdf) | `figures/fig_native_heatmap.pdf` |
| [`paper/build/figures/fig_native_legend.pdf`](../../paper/build/figures/fig_native_legend.pdf) | `figures/fig_native_legend.pdf` |
| [`paper/build/figures/fig_native_length.pdf`](../../paper/build/figures/fig_native_length.pdf) | `figures/fig_native_length.pdf` |
| [`paper/build/figures/fig_primary_effects.pdf`](../../paper/build/figures/fig_primary_effects.pdf) | `figures/fig_primary_effects.pdf` |
| [`paper/build/figures/fig_rq1_access.pdf`](../../paper/build/figures/fig_rq1_access.pdf) | `figures/fig_rq1_access.pdf` |
| [`paper/build/figures/fig_rq1_errors.pdf`](../../paper/build/figures/fig_rq1_errors.pdf) | `figures/fig_rq1_errors.pdf` |
| [`paper/build/figures/fig_rq2a_emission.pdf`](../../paper/build/figures/fig_rq2a_emission.pdf) | `figures/fig_rq2a_emission.pdf` |
| [`paper/build/figures/fig_rq2a_legend.pdf`](../../paper/build/figures/fig_rq2a_legend.pdf) | `figures/fig_rq2a_legend.pdf` |
| [`paper/build/figures/fig_rq2a_scores.pdf`](../../paper/build/figures/fig_rq2a_scores.pdf) | `figures/fig_rq2a_scores.pdf` |
| [`paper/build/figures/fig_rq2a_single3.pdf`](../../paper/build/figures/fig_rq2a_single3.pdf) | `figures/fig_rq2a_single3.pdf` |
| [`paper/build/figures/fig_rq2b_complete.pdf`](../../paper/build/figures/fig_rq2b_complete.pdf) | `figures/fig_rq2b_complete.pdf` |
| [`paper/build/figures/fig_rq2b_coverage.pdf`](../../paper/build/figures/fig_rq2b_coverage.pdf) | `figures/fig_rq2b_coverage.pdf` |
| [`paper/build/figures/fig_rq2b_distractor.pdf`](../../paper/build/figures/fig_rq2b_distractor.pdf) | `figures/fig_rq2b_distractor.pdf` |
| [`paper/build/figures/fig_rq2b_legend.pdf`](../../paper/build/figures/fig_rq2b_legend.pdf) | `figures/fig_rq2b_legend.pdf` |
| [`paper/build/figures/fig_rq3_errors.pdf`](../../paper/build/figures/fig_rq3_errors.pdf) | `figures/fig_rq3_errors.pdf` |
| [`paper/build/figures/fig_rq3_legend.pdf`](../../paper/build/figures/fig_rq3_legend.pdf) | `figures/fig_rq3_legend.pdf` |
| [`paper/build/figures/fig_rq3_multikey3.pdf`](../../paper/build/figures/fig_rq3_multikey3.pdf) | `figures/fig_rq3_multikey3.pdf` |
| [`paper/build/figures/fig_rq3_qa1.pdf`](../../paper/build/figures/fig_rq3_qa1.pdf) | `figures/fig_rq3_qa1.pdf` |
| [`paper/build/tables/tab_anchors.tex`](../../paper/build/tables/tab_anchors.tex) | `tables/tab_anchors.tex` |
| [`paper/build/tables/tab_composition.tex`](../../paper/build/tables/tab_composition.tex) | `tables/tab_composition.tex` |
| [`paper/build/tables/tab_composition_cont2.tex`](../../paper/build/tables/tab_composition_cont2.tex) | `tables/tab_composition_cont2.tex` |
| [`paper/build/tables/tab_confirmation_sampling.tex`](../../paper/build/tables/tab_confirmation_sampling.tex) | `tables/tab_confirmation_sampling.tex` |
| [`paper/build/tables/tab_design.tex`](../../paper/build/tables/tab_design.tex) | `tables/tab_design.tex` |
| [`paper/build/tables/tab_e5_versions.tex`](../../paper/build/tables/tab_e5_versions.tex) | `tables/tab_e5_versions.tex` |
| [`paper/build/tables/tab_elements.tex`](../../paper/build/tables/tab_elements.tex) | `tables/tab_elements.tex` |
| [`paper/build/tables/tab_experiments.tex`](../../paper/build/tables/tab_experiments.tex) | `tables/tab_experiments.tex` |
| [`paper/build/tables/tab_experiments_cont2.tex`](../../paper/build/tables/tab_experiments_cont2.tex) | `tables/tab_experiments_cont2.tex` |
| [`paper/build/tables/tab_native_full.tex`](../../paper/build/tables/tab_native_full.tex) | `tables/tab_native_full.tex` |
| [`paper/build/tables/tab_native_full_cont2.tex`](../../paper/build/tables/tab_native_full_cont2.tex) | `tables/tab_native_full_cont2.tex` |
| [`paper/build/tables/tab_native_full_cont3.tex`](../../paper/build/tables/tab_native_full_cont3.tex) | `tables/tab_native_full_cont3.tex` |
| [`paper/build/tables/tab_oracle_budget.tex`](../../paper/build/tables/tab_oracle_budget.tex) | `tables/tab_oracle_budget.tex` |
| [`paper/build/tables/tab_primary.tex`](../../paper/build/tables/tab_primary.tex) | `tables/tab_primary.tex` |
| [`paper/build/tables/tab_resources.tex`](../../paper/build/tables/tab_resources.tex) | `tables/tab_resources.tex` |
| [`paper/build/tables/tab_resources_cont2.tex`](../../paper/build/tables/tab_resources_cont2.tex) | `tables/tab_resources_cont2.tex` |
| [`paper/build/tables/tab_resources_cont3.tex`](../../paper/build/tables/tab_resources_cont3.tex) | `tables/tab_resources_cont3.tex` |
| [`paper/build/tables/tab_rq3.tex`](../../paper/build/tables/tab_rq3.tex) | `tables/tab_rq3.tex` |

## New and changed files

```text
M	analysis/paper_ledger.py
A	analysis/report_v16_bind.py
A	analysis/report_v16_check_tables.py
A	analysis/report_v16_feedback.py
A	analysis/report_v16_sources.py
M	paper/GLOSSARY.md
M	paper/README.md
M	paper/build/figures/fig_native_heatmap.pdf
M	paper/build/figures/fig_native_heatmap.png
M	paper/build/figures/fig_native_heatmap.values.csv
M	paper/build/figures/fig_native_legend.pdf
M	paper/build/figures/fig_native_legend.png
M	paper/build/figures/fig_native_length.pdf
M	paper/build/figures/fig_native_length.png
M	paper/build/figures/fig_native_length.values.csv
M	paper/build/previews/fig_native.png
M	paper/build/tables/tab_anchors.png
M	paper/build/tables/tab_anchors.tex
M	paper/build/tables/tab_experiments.png
M	paper/build/tables/tab_experiments.tex
M	paper/build/tables/tab_experiments_cont2.tex
M	paper/build/tables/tab_native_full.png
M	paper/build/tables/tab_native_full_cont3.tex
M	paper/build/tables/tab_primary.png
M	paper/build/tables/tab_primary.tex
M	paper/check_values.py
M	paper/figure_blocks.tex
M	paper/figures/make_figs.py
M	paper/overleaf.zip
M	paper/overleaf/main.tex
M	paper/panel_values.py
M	paper/preview.pdf
M	paper/preview_v2.pdf
M	paper/tables/make_tables.py
A	report/feedback-v16.md
M	report/numbers.csv
A	results/posthoc/report-v16/baseline-inventory.json
A	results/posthoc/report-v16/bindings/figure-sources.csv
A	results/posthoc/report-v16/bindings/figure-values.csv
A	results/posthoc/report-v16/bindings/numbers.csv
A	results/posthoc/report-v16/bindings/observations.csv
A	results/posthoc/report-v16/bindings/provenance.json
A	results/posthoc/report-v16/confirmation-budget.csv
A	results/posthoc/report-v16/exhibits/provenance.json
A	results/posthoc/report-v16/paired-items.csv
A	results/posthoc/report-v16/paired.csv
A	results/posthoc/report-v16/provenance.json
```
