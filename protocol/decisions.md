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
