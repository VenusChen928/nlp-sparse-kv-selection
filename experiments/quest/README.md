# Quest refresh and page size

| Question | Observation at 128K under the native protocol | Planned matched comparison |
|---|---|---|
| RQ1b. Does refreshing pages during decoding help? | Quest p8 scored 100 on multivalue. The answer contains multiple values, and the final score cannot tell us when their evidence was accessed. | E2 gives Frozen and Dynamic the same first selection. Track whether a value missed initially becomes visible before it is output, and whether the paired answer score changes. QA-1 is the short-answer contrast. |
| RQ2. When does page size matter? | On multikey-3, Quest p8 scored 48 and p16 scored 8. On single-3, both scored 100. | E3 compares p8 and p16 within each task at the same nominal budget and with the extrema estimator. Measure full UUID-span visibility, distractor exposure and actual visible tokens. E4 requires a development advantage of at least 10 RULER points for p8 on multikey-3 and explicit author approval. |

The first comparison changes refresh policy. The second estimates the page-size effect under a particular ranking rule. The native gap motivates both measuring the answer and examining which spans each page set contains. [Task and length scores](../../results/ruler_baselines/scores_by_task_length.csv) · [Frozen E2 design](../../protocol/FINAL_PROJECT_PLAN.md#rq1b-refresh-during-generation) · [Frozen E3 and E4 design](../../protocol/FINAL_PROJECT_PLAN.md#rq2-selection-granularity) · [Native Quest implementation](../../src/native/quest/common/)
