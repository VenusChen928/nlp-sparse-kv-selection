# RQ2 · Selection timing and page size

| Status | Comparison | Evidence |
|---|---|---|
| Completed | E2 matched the first Quest selection and compared freezing with per-step refresh. Multivalue used development n=50 and confirmation n=150. QA-1 used development n=50. | [F3 development](../../exhibits/figures/F3-refresh.pdf) · [Primary tests](../../exhibits/tables/T-primary.pdf) |
| Completed, post hoc | X1 applied the same Frozen rule to single-3, multikey-2 and multikey-3 (development n=50 per cell). | [Exploratory pairs](../../exhibits/tables/T-exploratory.pdf) |
| Completed | E3 compared p8 with p16 on multikey-3 on both splits and single-3 on development. The estimator was Quest extrema. | [F4](../../exhibits/figures/F4-granularity.pdf) |
| Skipped | E4 would have deepened one element after E3 already supplied the primary contrast and its control. | [Decision record](../../docs/design/decisions.md) |

All comparisons used 128K matched replay. [Native Quest implementation](../../baselines/quest/)
