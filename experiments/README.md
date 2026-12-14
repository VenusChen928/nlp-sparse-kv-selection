# Experiment guide

All measurements are complete. The native survey used each method's own access protocol. The controlled comparisons replayed the same prepared prompts at 128K. Development used 50 items per task, and confirmation used 150. [Alignment](ALIGNMENT.md) defines the shared budget, masks and scoring rules.

| Report section | Code directory | Internal ID | Result files and status |
|---|---|---|---|
| §2.1 and Figure 1 · native survey | [Native launcher](baselines/) | Native | [Task scores](../results/ruler_baselines/scores_by_task_length.csv) and [length means](../results/ruler_baselines/scores_by_length.csv) for six configurations |
| §3.2 · replay qualification | [Replay and qualification](matched_replay/) | E0 | [Qualification report](matched_replay/E0_REPORT.md) and [diagnostics](../results/e0_replay/) |
| §4 and Figure 2 · selection signal | [Scoring suffixes](matched_replay/) | E1 | [Primary contrasts](../results/gold_evidence/correction/primary/confirmation/primary.csv) for the true, neutral and mismatched questions on multikey-2. [Development controls](../results/matched_development/paired.csv) include CWE and QA-1. |
| §4 and Figure 3 · selection timing | [Dynamic and frozen pages](matched_replay/) | E2 | [Multivalue scores](../results/gold_evidence/correction/primary/confirmation/primary.csv) and [emission events](../results/matched_development/multivalue-emission/events.csv) |
| Selection timing · development extension | [Frozen-page extension](exploratory/) | X1 | [Four retrieval tasks and QA-1](../results/posthoc/prefix/static-versus-refresh.csv) |
| §4 and Figure 4 · selection unit | [Page size](matched_replay/) | E3 | [Multikey-3 confirmation](../results/gold_evidence/correction/primary/confirmation/primary.csv) and [development details](../results/matched_development/error-details/e3-paired-items.csv) |
| Design disposition | [Decision record](../docs/design/decisions.md#2026-12-10--analysis-freeze-and-e4-disposition) | E4 | Skipped at the freeze. No run or result. |
| §4 and Figure 5 · evidence access | [Corrected exchanges](evidence_edits/correction/), [whole sentence](evidence_edits/needle/) | E5 | [Version comparison](../results/gold_evidence/correction/primary/primary-versions.csv) and [visibility and accuracy](../results/gold_evidence/correction/diagnostics/arm-scores.csv) |
| Context around annotated evidence · Figure 5 | [Context controls](exploratory/), [prefix control](evidence_edits/final_prefix/), [composition](evidence_edits/composition/) | X2 and corrected follow-up | [Prefix-matched pairs](../results/gold_evidence/final-prefix/paired.csv), [FullKV comparison](../results/posthoc/report-v16/paired.csv) and [surrounding tokens](../results/gold_evidence/composition/paired.csv) |
| Appendix · dense-layer control | [First two layers](exploratory/) | X3 | [Development pairs](../results/posthoc/paired.csv) |
| Appendix · superseded checks | [Historical controls](exploratory/) | X4, X5 | [Earlier prefix pairs](../results/posthoc/prefix/paired.csv) and [eviction counts](../results/posthoc/prefix/x5-target-eviction-totals.csv). See the [superseded results](../results/README.md#superseded-results). |

The signal comparison changed only the suffix used for scoring. Generation always used the real question. The timing comparison used the same initial Quest selection in both arms. The page comparison kept the same extrema estimator. The evidence edits held width fixed and recorded which positions were removed.

[Replay launch scripts](matched_replay/slurm/) are historical entry points. Use the [registry](../provenance/runs/registry.tsv) to find each run's revision and the [redacted configuration](../provenance/run_configs/) to inspect its inputs. For CPU verification start at the [project guide](../README.md#verify-on-cpu).
