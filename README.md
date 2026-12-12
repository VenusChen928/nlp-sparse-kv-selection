# What Makes Sparse KV Selection Effective in Long-Context LLMs?

DS-GA 1011 · Fundamentals of NLP · Final report due December 14, 2026

Under restricted KV access, which selection strategies keep answer-relevant evidence visible, and when visibility changes, does the answer change?

We compared FullKV, Random KV Drop, post-prefill StreamingLLM, SnapKV and two Quest page sizes on the same 3,900 RULER_50 examples across 13 tasks and six lengths. The official scores establish where restricting access matters. For example, on 128K multikey-3, FullKV scored 100, SnapKV scored 4, and Quest scored 48 with eight-token pages and 8 with sixteen-token pages. Both Quest configurations scored 100 on single-3. What caused the 40-point gap on one task and no gap on the other? To answer that, we need evidence about the target span and distractors each policy actually made visible. [Scores by task and length](results/ruler_baselines/scores_by_task_length.csv) · [Means by length](results/ruler_baselines/scores_by_length.csv) · [Paired predictions](results/ruler_baselines/predictions/)

## Evidence for each question

The English figure and table packet includes the five figures, primary and exploratory comparisons, appendices, three item-level cases and the checked numerical ledger. [PDF and PNG index](report/README.md) · [Numbers and sources](report/numbers.csv)

All five prespecified comparisons passed Holm correction on the 150-item confirmation split. The repaired E5 evicts the lowest eligible SnapKV ranks. Its Gold-minus-Random difference was 60.67 points on the same items previously evaluated with the defective rule. [Corrected primary families](results/gold_evidence/correction/primary/primary-versions.csv) · [Archived deviation](report/tables/A-E5-versions.pdf)

The post hoc development rounds compared fixed and refreshed selections, surrounding context, and full attention in the first two layers. Corrected whole-needle Gold scored 68 on multikey-3 and corrected document Gold scored 46 on QA-1. Equal-width random surrounding context scored 90 and 72. Prefix coverage differs between these constructions. [Four-arm comparison](report/tables/T-RQ3.pdf) · [Superseded prefix experiments](report/tables/A-controls.pdf)

| Research question | Evidence from native baselines or historical diagnostics at 128K | Matched replay comparison |
|---|---|---|
| RQ1a. Does the scoring question help SnapKV find the target? | On multikey-2, SnapKV scored 30 even with the true question present. | Change only the scoring suffix. Track visibility of the target and distractor and which value is output. [SnapKV question conditioning](experiments/snapkv/) |
| RQ1b. Does Quest need to refresh its pages during generation? | Quest p8 scored 100 on multivalue. The final score leaves open whether the first selection already sufficed. | Freeze or refresh from identical first pages. Check when each initially missed value first becomes visible and whether it is generated. [Quest refresh](experiments/quest/) |
| RQ2. When does Quest page size matter? | The p8/p16 gap varied across the two UUID tasks above. | Compare p8 and p16 under Quest extrema scoring. Measure full target coverage, distractor exposure, actual visible budget and score. [Quest page size](experiments/quest/) |
| RQ3. Does restoring missed evidence rescue an answer? | On QA-1, the gold in-place mask scored 72 and FullKV scored 52. This diagnostic changed which evidence was available. [Oracle results](results/gold_evidence/oracle_summary.md) | On multikey-3, compare restoring gold with inserting random tokens into the same SnapKV slots. Count rescues, regressions and errors with the whole target visible. [Evidence replacement](experiments/gold_evidence/) |

The RULER baselines use their native access policies. E0 qualified matched replay for E1–E5, so the first answer token can depend on sparse selection. Development used 50 examples per cell. Confirmation used the frozen five-test family on 150 examples per primary cell, disjoint from development. The E5 correction reused the original confirmation identities. [Frozen plan](protocol/FINAL_PROJECT_PLAN.md) · [Run matrix and implementation decisions](WORKSPACE_PLAN.md)

## Find the project materials

| Looking for | Where to go |
|---|---|
| Course instructions, proposal and feedback | [Course documents](docs/course/) |
| Experimental definitions, methods and scoring | [Experiments](experiments/) · [Benchmark and scoring](protocol/BENCHMARK_AND_SCORING.md) · [Research decisions](protocol/decisions.md) |
| Results for analysis or the report | [RULER comparisons](results/ruler_baselines/) · [Gold diagnostics](results/gold_evidence/) |
| Code to rerun inference or verify the scores on CPU | [Reproduction guide](docs/REPRODUCTION.md) · [Native source](src/native/) · [Analysis scripts](analysis/) |
| Inputs, versions and original run configurations | [Source manifest](provenance/upstream.json) · [Native configurations](provenance/native_configs/) · [Implementation audit](docs/KV_SELECTION_AUDIT.md) |
