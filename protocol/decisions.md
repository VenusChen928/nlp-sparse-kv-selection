# Research decisions

## 2026-12-08 · Organize the study around evidence for the research questions

The RULER_50 reproductions establish the phenomena reported in Methods, Results and Figure 1. Each matched comparison supplies additional evidence about a specific explanation. For example, the native 48 versus 8 Quest scores on 128K multikey-3 motivate measuring UUID-span completeness when page size changes under matched replay. The gold in-place diagnostic motivates testing whether restoring missing evidence at the same budget rescues answers. [Measured scores](../results/ruler_baselines/scores_by_task_length.csv) · [Gold evidence](../results/gold_evidence/oracle_summary.md)

Use the experimental question and protocol to label work across the repository. Record completion separately for each measurement or comparison. Store definitions in `experiments/`, compact measured outputs in `results/`, and scoring and plotting code in `analysis/`. The frozen design governs experiment arms, budgets, tests and splits. [Study plan](FINAL_PROJECT_PLAN.md)

## 2026-12-08 · Language and provenance

Use Chinese for conversation with the author and English for repository documents, experiment records and GitHub updates. Keep original run IDs, dates, commits, paths and hashes in provenance metadata so readers can trace each result to its inputs.
