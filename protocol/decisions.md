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
