# Results by report exhibit

The numbering below follows the final report. For each panel, follow the `id` column in its values CSV to the [numeric ledger](../exhibits/numbers.csv). The ledger gives the unrounded value, denominator, split, protocol, source file and revision. [Paired item scores](scoring/paired-items.csv) support the matched comparisons. The [run registry](../provenance/runs/registry.tsv) connects each run to its code and input hashes.

## Figures

| Figure | Question | Source CSVs | Plotted values |
|---|---|---|---|
| 1 | How do native scores change with length, and which tasks separate methods at 128K? | [Length means](ruler_baselines/scores_by_length.csv), [task scores](ruler_baselines/scores_by_task_length.csv), [source rows](posthoc/report-v16/bindings/figure-sources.csv) | [Length](../paper/build/figures/fig_native_length.values.csv), [heatmap](../paper/build/figures/fig_native_heatmap.values.csv) |
| 2 | How does the SnapKV scoring question affect multikey-2? | [Development arms](matched_development/arms.csv), [error types](matched_development/error-details/error-types.csv), [confirmation contrasts](gold_evidence/correction/primary/confirmation/primary.csv) | [Evidence access](../paper/build/figures/fig_rq1_access.values.csv), [errors](../paper/build/figures/fig_rq1_errors.values.csv) |
| 3 | How does freezing the first Quest selection compare with selecting at every step? | [Task scores](posthoc/prefix/static-versus-refresh.csv), [emission events](matched_development/multivalue-emission/events.csv), [summary](matched_development/multivalue-emission/summary.csv) | [Scores](../paper/build/figures/fig_rq2a_scores.values.csv), [emission](../paper/build/figures/fig_rq2a_emission.values.csv) |
| 4 | What changes between 8- and 16-token pages on multikey-3? | [Arms](matched_development/arms.csv), [paired items](matched_development/error-details/e3-paired-items.csv), [confirmation](gold_evidence/correction/primary/confirmation/primary.csv) | [Competition](../paper/build/figures/fig_rq2b_distractor.values.csv), [token coverage](../paper/build/figures/fig_rq2b_coverage.values.csv), [complete values](../paper/build/figures/fig_rq2b_complete.values.csv) |
| 5 | What happens when evidence is restored or its context is replaced? | [Corrected arms](gold_evidence/correction/diagnostics/arm-scores.csv), [prefix pairs](gold_evidence/final-prefix/paired.csv), [context composition](gold_evidence/composition/paired.csv), [FullKV pairs](posthoc/report-v16/paired.csv) | [Multikey-3](../paper/build/figures/fig_rq3_multikey3.values.csv), [QA-1](../paper/build/figures/fig_rq3_qa1.values.csv) |

## Tables

| Table | Report location and content | Source files |
|---|---|---|
| 1 | §2.1 · Four sparse methods compared by request use, scoring signal, timing, granularity, selection scope, skipped tokens and output budget | [Method implementations](../baselines/), [resource CSV](../exhibits/data/T1-resources.csv), [working method table](../paper/build/tables/tab_elements.tex). This qualitative table has a [header-only values CSV](../paper/build/tables/tab_elements.values.csv). |
| 2 | §3.2 · 128K conditions for signal, timing, page size, evidence and context | [Condition definitions](../experiments/ALIGNMENT.md), [development arms](matched_development/arms.csv), [context pairs](gold_evidence/final-prefix/paired.csv), [numeric cells](../paper/build/tables/tab_experiments.values.csv) |
| 3 | §4 · Five primary tests on each split | [Development](gold_evidence/correction/primary/development/primary.csv), [confirmation](gold_evidence/correction/primary/confirmation/primary.csv), [paired contrasts and adjusted tests](../exhibits/data/T-primary.csv) |
| 4 | Appendix A · Complete native scores across 13 tasks, six lengths and six configurations | [468 cells](ruler_baselines/scores_by_task_length.csv), [36 means](ruler_baselines/scores_by_length.csv), [all table values](../paper/build/tables/tab_native_full.values.csv) |
| 5 | Appendix B · Native access versus matched replay at 128K on six tasks | [Paired scores](matched_development/native-replay.csv), [comparison rows](../exhibits/data/T-anchors.csv), [table values](../paper/build/tables/tab_anchors.values.csv) |
| 6 | Appendix C · Single-3 UUID at subset position 11 | [Verbatim outputs](../exhibits/data/cases-verbatim.csv), case A. Read `first_pct`, `across_pct` and `final_pct` for first-step, mean and last-step visibility. [Case A rows](../exhibits/data/case-A.csv) |
| 7 | Appendix C · Multikey-3 UUID at subset position 23 | [Verbatim outputs](../exhibits/data/cases-verbatim.csv), case B. [Case B rows](../exhibits/data/case-B.csv) |

### Working tables omitted from the final report

The [design implications worksheet](../paper/build/tables/tab_design.values.csv) and [confirmation sampling worksheet](../paper/build/tables/tab_confirmation_sampling.values.csv) are historical working tables. Appendix B discusses sampling in prose. The [split summary](../exhibits/data/A-split.csv) and [fixed manifest](../provenance/splits/fixed150-128k/manifest.json) document the item choices.

## Superseded results

- **Earlier E5 exchange.** [Original development tests](matched_development/primary-frozen.csv) and [original confirmation tests](matched_confirmation/primary.csv) used the wrong eviction order for E5. The [audit](gold_evidence/eviction-audit/historical-summary.csv) explains the high-rank losses. The [version comparison](gold_evidence/correction/primary/primary-versions.csv) preserves both estimates. Use the corrected families in Table 3. [The authors disclosed reuse of the confirmation set](../docs/design/decisions.md#2026-12-11--correct-reversed-e5-eviction-rank).
- **Earlier sentence and document edits.** The historical [whole-needle](gold_evidence/multikey3-needle/items.csv) and [QA restoration](gold_evidence/qa1-restoration/arms.csv) results share the earlier exchange order. Use the [corrected diagnostics](gold_evidence/correction/diagnostics/arm-scores.csv).
- **X4 and X5.** The [earlier prefix checks](posthoc/prefix/paired.csv), [historical X4 comparison](gold_evidence/correction/diagnostics/historical-x4.csv) and [X5 eviction counts](posthoc/prefix/x5-target-eviction-totals.csv) were omitted from the final report and are retained for disclosure. Use the [final prefix comparison](gold_evidence/final-prefix/paired.csv) for Figure 5. Other timing and context controls remain identified by their own arms.
- **Retired split.** The [seed-42 sampling record](../provenance/splits/fresh150-128k/SUPERSEDED.md) was superseded before confirmation. The fixed positions above define the published cohort.
