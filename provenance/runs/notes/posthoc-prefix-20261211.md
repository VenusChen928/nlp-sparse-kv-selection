# Final development prefix interventions

The authors approved these four post hoc exploratory matched-replay cells after seeing the X2 results. Each uses the original 50 RULER_50 items at context length 131072 on one H100. The cap is four simultaneous elements, two hours per element, eight CPU cores and 128 GiB per element, with no dependencies. The recorded historical controls spent a total of 1.87 H100-hours in generation. The longest control took 35.9 minutes before startup, auditing and official evaluation. [Decision and X5 clarification](../../../docs/design/decisions.md) · [Array matrix and reference times](../../../archive/WORKSPACE_PLAN.md)

## Pre-submission checks

The pinned CPU suite passed all seven tests. The swap leaves the protected tail and head quota intact, fills every missing prefix token, and evicts the lowest-ranked eligible positions. Gold remains complete on X4. A constructed X5 case verified the separate counts for evicted target positions, occurrences across heads and heads losing a complete target.

On all 50 archived multikey-3 G+Snap selectors the reconstructed hash matched the historical control. The CPU check covered 57,600 item/layer/head combinations. All retained the full sentence, tail, complete prefix and a width of 1,920 after the swap. The median swap count was 25 per head, with a range of 0–30. The single-3 prefix is 30 tokens on all 50 hash-matched prompts. The registered X2 boundaries are 31 on QA-1 and 30 on multikey-3. [Actual-mask CPU audit](../../../results/posthoc/x4-prefix-preflight.json) · [Single-3 prompt audit](../../../results/posthoc/single3-prefix.json)

## Submission and output

Slurm accepted array `26291972` from the dispatch initiated at 2026-12-11 06:06:14 EST. The execution revision is `88801472c78452b80472115ade12762a99c5638e`.

| Slurm element | Task | Arm | Config SHA-256 |
|---|---|---|---|
| 26291972_0 | qa_1 | snap_gold_prefix | 718ed1f2db4da154b6166c14ac418a0e925387e57e5177745e620441fe214862 |
| 26291972_1 | niah_multikey_3 | snap_gold_prefix | c7c86eef254c1f37084dcf251e87e6bde05d7cd4d13a5e5a6491fccefd5adc41 |
| 26291972_2 | niah_single_3 | snap_correct_prefix | 022bba00e5a24725473dc3a24bcb6c21a40a4aef5fbbfd6e6160327d846f99e3 |
| 26291972_3 | niah_multikey_3 | snap_correct_prefix | 7f6b88bbb7ac752e78f45b0d9d5bda7cece80a27cdf13f0089c698e704576045 |

The stdout and stderr paths are `artifacts/posthoc-x45-20261211/slurm_log/<array>_<index>.{out,err}`. Configs, traces and official scores belong to each run's separate `artifacts/dev-posthoc-20261211-<task>-<arm>/` directory. The dispatch receipt records acceptance. The authors requested a single status check on their next request. Analyze the outcomes after all four official evaluations are complete. [Paired analysis and table definitions](../../../results/posthoc/README.md)

```bash
sacct -X --array -j 26291972 --format=JobID,State,Elapsed,ExitCode,Reason
```

## Completion on December 11

At the 07:06 EST accounting check, all four elements were COMPLETED with exit code 0:0 and each had 50 official scores. The elapsed allocations by index were 20:15, 36:54, 30:48 and 36:04, totaling 2.07 H100-hours. The registered reader paired all ten planned arm/reference comparisons by original item and prompt identity. It reproduced the original Snap selectors, checked complete X4 gold and prefix visibility, and reconciled the X5 head-loss counts with the original and modified target coverage. [Final report](../../../results/posthoc/prefix/REPORT.md) · [Run and result hashes](../../../results/posthoc/prefix/provenance.json)
