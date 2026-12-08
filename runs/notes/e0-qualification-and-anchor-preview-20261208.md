# H100 qualification and first development batch · preview 2026-12-08

## E0 qualification · pending submission approval

One H100 80 GB, 8 CPUs, 128 GiB host RAM and two hours per element, partition `h100_tandon`, account `torch_pr_637_tandon_advanced`. Array `1-4%2` limits simultaneous GPUs to two. Each task has six common conditions: dense reference, all-visible replay, Snap Correct mask, physical SnapKV, Quest p8 Dynamic mask and matched gather. The sparse experimental arms in both batches apply masks. Physical and gather conditions are qualification checks. Each item is paired across every condition in its task.

| Array | Task | Dev subset positions | Cap | Additional conditions | Generations |
|---:|---|---|---:|---|---:|
| 1 | niah_multikey_3 | 0, 1 | 128 | Quest p16, Snap Gold, Snap Random, needle present, needle removed | 22 |
| 2 | niah_multivalue | 0, 2 | 128 | Quest Frozen, needle present, needle removed | 18 |
| 3 | cwe | 1, 13, 46 | 120 | Snap Blind | 21 |
| 4 | qa_1 | 0, 9 | 32 | Snap Blind, Quest Frozen | 16 |

Nine items, 77 generations. The existing unscored multikey-2 smoke keeps its original label. The row choices use native output lengths. For multivalue row 2 and QA-1 row 9, all three native anchors reached the cap. QA-1 row 0 took six tokens. CWE row 1 reached 120 with both native Random KV Drop and StreamingLLM. CWE row 13 produced 72 with SnapKV and row 46 produced 70 with both FullKV and Quest p8. The actual matched lengths, cap hits, per-arm wall seconds, peak allocated and reserved GiB will determine coverage.

The shared configuration uses the pinned Qwen3-4B-Instruct-2507 checkpoint and tokenizer, BF16 greedy, seed 42, RULER_50 development cell 131072, chat_with_answer_prefix, dense scaffold and original-position final-token unified replay. Budget 2,048, generated reserve 128, at most 1,920 prompt positions. SnapKV has 1,888 voted + 32 protected positions per query head, kernel 5. Quest uses extrema, p8 unless specified, and reports its first two dense layers separately. Score the continuation with the official evaluator and export item IDs and scores. The approved strict tie rule and warning thresholds are pinned in each configuration. [Qualification alignment](../../experiments/ALIGNMENT.md#qualification-configuration--december-8)

Run IDs are `e0-qualification-h100-20261208a-<task>`. Configs and per-item records live in `artifacts/<run_id>/`. Logs will be `artifacts/e0-qualification-h100-20261208a-panel/slurm_log/%A_%a.{out,err}`. Allow approximately 0.6–1.2 H100-hours in total, about 25–50 elapsed minutes after resources become available with concurrency two. This is a planning range from the two-item smoke, with extra time for longer greedy trajectories and four worker startups. Timeouts apply per element. [Resolved array mapping](../../artifacts/e0-qualification-h100-20261208a-panel/tasks.tsv)

## First development batch · conditional on E0 report approval

Proposed array `0-17%2` with one task/anchor cell per element. Groups of three, ordered FullKV all-visible replay, SnapKV Correct mask and Quest p8 Dynamic mask. Each cell has 50 original development rows, positions 0–49. Total 18 cells and 900 generations. Reuse the shared configuration above with each task's official cap, and the same Slurm resource request per element. Use independent per-cell run IDs `dev-anchors-20261208a-<task>-<arm>`, output `artifacts/<run_id>/` and logs `artifacts/dev-anchors-20261208a/slurm_log/%A_%a.{out,err}`. Print and hash the resolved cell configurations, verify the source and input identities, and register each cell before dispatch after the E0 decision.

| Indices in anchor order | Task | Cap |
|---|---|---:|
| 0, 1, 2 | niah_multikey_2 | 128 |
| 3, 4, 5 | niah_multivalue | 128 |
| 6, 7, 8 | niah_multikey_3 | 128 |
| 9, 10, 11 | niah_single_3 | 128 |
| 12, 13, 14 | cwe | 120 |
| 15, 16, 17 | qa_1 | 32 |

Pilot means were 19.55 seconds per all-visible item, 21.13 for Snap mask and 22.22 for Quest mask. Scale each native 50-item task time by its method's measured replay-to-native multikey-2 ratio. This projects **5.55 H100-hours** for the 18 inference cells. Adding the pilot's 48.61 seconds outside arm timers once per element gives **5.80 H100-hours**. Reserve **7 H100-hours** for planning. At concurrency two that is about 3–4 hours after allocation. The mask pilot timed short generations. Selected long-output qualification rows will be shown separately when revising the model so their lengths do not stand in for all 50 rows. [Projection code](../../experiments/e0_replay/render.py) · [Per-cell estimate](../../artifacts/anchor-preview-20261208/budget.json)

Persist the full UUID span's mean token coverage and the fraction of individual layer/head selections covering it, the union reference, prediction, official score and source identity for each single-3 Snap anchor item. Join all 48 native errors on those identities after completion. The 18 anchors are a subset of the 28-cell panel. The remaining ten development cells require their own later submission.

After either submission, report the array ID, mapping, expected time, log paths and the commands below. A later author status request triggers one check.

```bash
squeue -j <array_id> -o '%i %T %M %R'
sacct -X -j <array_id> --format=JobID,State,Elapsed,ExitCode
```

## CPU validation before dispatch

The exact nine qualification positions were rendered with the pinned tokenizer. All label audits passed, and the private suffix lengths agreed within each item. The source-index pairs for multikey-3, multivalue and QA-1 were (118763, 120815), (579715, 274624) and (5, 95). The three CWE source indices were 15, 135 and 465. Nine CPU regression tests passed, including warning-only behavior, strict tie-boundary equality and hard ID discrepancies. An independent official-evaluator fixture verified preserved non-contiguous row IDs and an empty answer. Qualification outcomes remain unobserved.

All four resolved configs passed the checkpoint, tokenizer, manifest, source row, budget and code checks against the alignment specification. The registry contains four unique `preflight_verified` entries at inference revision `a585892aefbf6877a3affe7e3c0efdb5d7906dc9`. The development manifest SHA-256 is `f20eba7a498551cb2a12b5b803d3860383cdb5cb541ab4b0f6fd5cbc663141a9`. The full config digests are preserved with the task IDs. [Registry](../registry.tsv) · [Preview hashes](../../artifacts/e0-qualification-h100-20261208a-panel/review.sha256)
