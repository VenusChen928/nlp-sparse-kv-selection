# December 11 E5 correction

The inference revision is `95f2a07`. The study reuses the parent data, tokenizer, matched replay, official evaluator and decode settings. Each layer and query head retains 1,888 voted positions and the final 32 protected prompt positions. Gold and Random evict identical lowest eligible ranks. See the [task map and cost](../../../archive/WORKSPACE_PLAN.md#december-11-registered-e5-correction), [implementation decision](../../../docs/design/decisions.md) and [historical rank audit](../../../results/gold_evidence/eviction-audit/README.md).

CPU validation passed six correction tests, eleven shared replay/qualification/visibility tests, three historical prefix tests and two nested-restoration tests. The correction tests compare the actual native top-k scores with the selected eviction sets in multiple heads. They exercise retained and genuinely low-ranked prefix tokens, paired random donors, full and partial fits, score ties, nested sentence restoration and the production selector entry point. The runner checks the actual net set difference independently on each item, layer and head. Ranks are obtained during the approved dense prefill. Historical masks are reconstructed for audit on CPU with no additional model forward or generation.

The batch task table and Slurm logs are under `artifacts/e5-correction-20261211/`. Each registered output has its own `items.jsonl`, decoded-label log, `official/`, and retained-file checksums. Raw ranked Original IDs are kept once per split, task and item under `visibility/`. The whole-sentence and QA document elements also retain the per-layer/head historical high-end count, distractor counts and how many remain absent after X4.

After all ten elements finish and receive official scores, use the pinned environment with explicit roots:

```bash
export PROJECT_DIR="$PWD/src/native"
"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/corrected_e5_primary.py" --runs "$PWD/artifacts" --output "$PWD/artifacts/e5-correction-20261211/primary"
"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/corrected_e5_diagnostics.py" --runs "$PWD/artifacts" --output "$PWD/artifacts/e5-correction-20261211/diagnostics"
```

The primary driver reconstructs the frozen files from the immutable Git revision. It extends a temporary development provenance catalog and substitutes only corrected E5 run IDs in each archived roster. Both within-split Holm families are recomputed. It verifies that every statistic except the family-adjusted p-value is unchanged in the other four rows. Publish the corrected families next to the original families, update the RQ3 comparisons and figures, and retain the affected historical results in the appendix.

Before dispatch, all ten 50-item configurations passed the parent and manifest checks. A preflight call into the analysis driver stopped at the cohort-status gate before reading outcomes or creating result files.

## Slurm receipt

Slurm accepted array **26315307** on the submission initiated at 2026-12-11 12:21:22 EST. All ten elements are independent, with a concurrency cap of ten, one H100, eight CPUs, 128 GiB host memory and a 120-minute limit each. The 250 unique rendered prompts matched their archived token hashes (100 development and 150 confirmation). Historical matched allocations give an estimate of 6.15 H100-hours. The longest parent took 2,998 seconds.

| Element | Run ID | Config SHA-256 |
|---|---|---|
| 26315307_0 | dev-e5fix-20261211-niah_multikey_3-snap_gold | 3cf3a3f6442bfd51433df901e250362d7d31e697a44616aeb2b277617211e893 |
| 26315307_1 | dev-e5fix-20261211-niah_multikey_3-snap_random | 0d8fbf7612d516036ce05df197b404f3f45cf2b4130ff0bbf0230ee457b69979 |
| 26315307_2 | confirm-e5fix-20261211-niah_multikey_3-snap_gold-s0 | b5214c59d10b2061e521ef508046dc80dacaa44ff56507906e8f3c9831684d2c |
| 26315307_3 | confirm-e5fix-20261211-niah_multikey_3-snap_gold-s1 | 7d9e81834d3bbb979123530be78a5798ebe6381a9e27203069b15c48635ac066 |
| 26315307_4 | confirm-e5fix-20261211-niah_multikey_3-snap_gold-s2 | 19b8601f865a5b414be4d33c598fa69e8cd7127d0f3d06cb306047df8c91320e |
| 26315307_5 | confirm-e5fix-20261211-niah_multikey_3-snap_random-s0 | 3be11f3ba79f3f636d830a7d8111b6949b48d675044af80760ed81a094bf8d01 |
| 26315307_6 | confirm-e5fix-20261211-niah_multikey_3-snap_random-s1 | 7fe821b11cd68b89382437332b8bf473a06d7241065f92a48ea06851e59636ec |
| 26315307_7 | confirm-e5fix-20261211-niah_multikey_3-snap_random-s2 | f00c0ad55888ba7c3f2d754c480a4fcbcc0455474755630b675e9d3372095d3a |
| 26315307_8 | dev-e5fix-20261211-niah_multikey_3-snap_gold_needle | c67321802aba2bd62530aa09751d3e811e5244af51651724f05cec0eaed2410b |
| 26315307_9 | dev-e5fix-20261211-qa_1-snap_gold | 8043efecfc8ff580ea3c50f6f31b4bd1f565f75ac00b6e37d8bcc6a503df8f4f |

Logs use `artifacts/e5-correction-20261211/slurm_log/26315307_<index>.{out,err}`. The receipt records submission only.

```bash
squeue -r -j 26315307
sacct -X --array -j 26315307 --format=JobID,State,Elapsed,ExitCode,Reason
```

## Completion on December 12

Array 26315307 completed all ten elements with exit code 0:0. All 500 generations received official item scores. The last element ended at 00:23:43 New York time on December 12. The allocation totaled 21,387 H100-seconds (5.94 H100-hours). [Slurm accounting](../../../results/gold_evidence/correction/slurm-accounting.csv) · [Run revisions, inputs and output hashes](../../../results/gold_evidence/correction/diagnostics/run-sources.json)

The frozen driver verified paired identities and the other four contrasts, then recomputed the five-test family within each split. The independent mask audit verified the same Original and eviction hashes in both E5 arms on 200 paired items. All 115,200 development layer/head/item comparisons across the two RQ3 tasks have the same width for corrected Snap+Gold and G+Random. [Primary families and prior versions](../../../results/gold_evidence/correction/primary/primary-versions.csv) · [Head-width checks](../../../results/gold_evidence/correction/diagnostics/rq3-widths.csv) · [Prefix counts](../../../results/gold_evidence/correction/diagnostics/prefix.csv)

Final CPU verification matched all 440 files in the ten retained-file manifests. The publication builder re-scored 23,400 native predictions and verified 2,514 numerical ledger entries, including the corrected families, RQ3 pairings, prefix counts and archival comparisons. [Publication index](../../../exhibits/README.md) · [Numeric lineage](../../../exhibits/numbers.csv)
