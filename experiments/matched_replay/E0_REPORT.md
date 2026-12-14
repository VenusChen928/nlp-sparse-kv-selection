# E0 replay report · December 8, 2026

**The unscored H100 smoke completed. Formal E0 qualification awaits author review.** On both 131072 multikey-2 items, all-visible replay reproduced the dense token sequence, physical and masked SnapKV agreed, and Quest gather and mask agreed. Removing the needle changed both numeric answers from correct to incorrect. The first token stayed the same on both items. The Correct, Blind and Mismatched conditions exercised the runner. No official evaluation was invoked for this pilot.

## Run and input identity

Run `e0-smoke-h100-20261208b-niah_multikey_2`, Slurm array element `25999160_0`, completed with exit code 0 on one NVIDIA H100 80GB. The pinned container loaded Qwen3-4B-Instruct-2507 and its tokenizer from the same checkpoint. Seed 42, BF16, greedy, true chat prompt with answer prefix, cap 128. The five earlier H200 requests were cancelled while pending with zero GPU allocation. One H100 preview was superseded before dispatch. Each attempt has a separate registry entry. [Registry](../../provenance/runs/registry.tsv) · [Smoke run note](../../provenance/runs/notes/e0-smoke-h100-20261208b.md) · [Resolved configuration](../../artifacts/e0-smoke-h100-20261208b-niah_multikey_2/config.json)

| Input or output | Verified identity |
|---|---|
| Inference revision | `a69f4d6c1663e29622c8cb32c766e66bd72c0e30` |
| Resolved configuration SHA-256 | `0b3123e8b71fd5055df246713bfb932ca37084daeac5e5fbeaa3c079b0b9febc` |
| Model manifest SHA-256, ten checkpoint/tokenizer files verified | `6958d98aa1e49f18927df0448465f08e9f7048784b6af11b10638fd13a627a33` |
| RULER_50 development manifest SHA-256 | `f20eba7a498551cb2a12b5b803d3860383cdb5cb541ab4b0f6fd5cbc663141a9` |
| Prepared multikey-2 development cell SHA-256 | `9c7030e475bc1ff64559640fffc74362cfa4db74eaf01eaabeea2478af2ddd49` |
| Raw 20 item-by-arm records SHA-256 | `c2a07aefd1e048686c5ad3e22df408da54b4005ca2a810b9f3f9c107930b140a` |
| Positions / source indices / actual prompt lengths | 0 / 234552 / 130915 tokens and 1 / 145745 / 130836 tokens |

The preflight printed the resolved configuration, checked the arm specification and input hashes before submission, and repeated the integrity checks on the worker. The accepted pilot predates the restoration of the full development matrix. Both versions specify the same multikey-2 pilot arms. [Printed preflight](../../artifacts/e0-smoke-h100-20261208b-pilot/preview-0.log) · [Matrix decisions](../../docs/design/decisions.md)

## Status of the nine checks

| Check | Observed status | Evidence and remaining scope |
|---|---|---|
| 1. Dense / all-visible | Smoke pass on both items | All 22 greedy tokens agreed through EOS. The first token and decoded answers agreed. Floating-point differences are tabulated below. |
| 2. Target removal | Answer-level smoke pass on both items | Both full-span fractions changed from 1 to 0 and both answers became wrong. Neither first token changed. See the literal outputs below. |
| 3. Budget | Smoke pass on all 172 sparse decode steps | Every sparse layer/head had the expected common prompt width for its method. Snap used 1,888 voted + 32 protected. Quest p8 used 1,907 and 1,908 positions, leaving 13 and 12 slots unused. All generated positions entered the count once. Maximum realized total was 1,934. Quest layers 0 and 1 retained the full prompt plus generated KV. Matched p8/p16 occupancy across tail lengths passed on CPU. Production p16 and Frozen still await qualification. |
| 4. Physical / masked SnapKV | Smoke pass on position IDs, tokens and text | Identical ordered per-layer/head ID digests for both static selections at B=2048. Both backends produced the same 19 greedy tokens. Official per-item score parity awaits authorized qualification. |
| 5. Quest gather / mask | Smoke pass on positions, tokens and text | The gather pages were reapplied on the same prefixes. All 22 applied position-ID digests and output tokens matched. Official per-item parity awaits qualification. |
| 6. Evidence labels | CPU structural audit passed, 25/25 | Dev rows 0–4 for each of five tasks had zero flags. The audit prints every labeled target and distractor with original coordinates and decoded text. Multikey-3 had one intact UUID per row, multivalue four target values, CWE 300 target occurrences, QA-1 one gold document per row. [Inspection script](inspect_labels.py) |
| 7. E1 suffix isolation | Construction passed on CPU and execution passed on both pilot items | Both key occurrences were replaced in the private question and answer prefix. Correct/Blind/Mismatched lengths were 42/42/42 and 36/36/36. Final 32 protected IDs and the true generation-prompt digest matched within each item. Printed suffixes and digests are retained in the worker log. [Worker output](../../artifacts/e0-smoke-h100-20261208b-pilot/slurm_log/25999160_0.out) |
| 8. Visibility metrics | CPU tests passed and pilot logging verified | Seven reduced-size tests passed in the pinned container. In the fragmented fixture, full-span coverage across individual layer/heads is 0.5, mean token coverage 0.75, and union full coverage 1.0. The pilot logs the per-layer distribution, token coverage and distractor exposure. Production UUID and four-value traces await qualification. [Visibility fixtures](../../tests/test_e0_visibility.py) · [Application fixtures](../../tests/test_e0_application.py) |
| 9. Cost | Multikey-2 measured for ten arm types | The per-item table includes instrumentation. QA-1 and a long-output task are needed to replace the native full-panel proxy. |

The five CPU label dumps are in the registry paths of `e0-mk2-01`, `e0-mk3-01`, `e0-mv-01`, `e0-cwe-01` and `e0-qa1-01`, each named `cpu_label_review.jsonl.gz`. Multikey-2 row 0 used `idiotic-muscatel` (Correct), `neutral-x-x-x-x-x` (Blind) and `icky-vegetarianism` (Mismatched) in both suffix locations. Row 1 used `panoramic-wingtip`, `neutral-x-x` and `tacit-drop`.

## Backend agreement and disagreements

The dense reference and all-visible replay share the dense prefill partition. The reference reads logits from the dense suffix forward. Replay crops the final prompt KV and recomputes that token in a one-token forward at its original RoPE position. The implementations use BF16. The changed forward shape for dense replay and changed reduction layouts for mask versus physical/gather can yield different logits. The pilot does not isolate a particular kernel as their cause.

Each row gives the largest vocabulary-wide absolute logit difference observed at any common-prefix step, the largest stepwise vocabulary mean absolute difference and the smallest reference top-two margin. The CSV contains the maximum, mean, reference margin and argmax equality separately for all 63 comparable steps. The ordered position tensor covers every selected query head and sparse layer. Static SnapKV is checked once per item and Quest is checked at each common-prefix step. [Stepwise logit diagnostics](../../results/e0_replay/e0-smoke-h100-20261208b-steps.csv)

| Row | Backend pair | Common steps | Largest max | Largest mean | Min. reference margin | First ID on both | Full token/text agreement |
|---:|---|---:|---:|---:|---:|---:|---|
| 0 | Dense / all-visible | 11 | 0.50000 | 0.10402 | 7.25 | 3070 | Yes |
| 1 | Dense / all-visible | 11 | 0.75000 | 0.14147 | 5.25 | 3070 | Yes |
| 0 | Snap mask / physical | 11 | 0.78125 | 0.15325 | 3.00 | 3070 | Yes |
| 1 | Snap mask / physical | 8 | 0.78125 | 0.13315 | 1.50 | 3070 | Yes |
| 0 | Quest gather / mask | 11 | 0.56250 | 0.12471 | 6.25 | 3070 | Yes |
| 1 | Quest gather / mask | 11 | 0.62500 | 0.18508 | 6.25 | 3070 | Yes |

**Disagreeing items.** No position-ID, greedy-token or decoded-answer disagreements occurred in the three parity pairs. All six pair/item comparisons had nonzero logit deltas. The two intended answer changes in the needle ablation are listed below. First-token ID 3070 decodes to a space and two asterisks on both items. These rows demonstrate sensitivity of the subsequent numeric answer. A change in first-token ID remains unobserved.

| Subset position | Source index | Gold | With needle | After removal | Full-span fraction, with / removed |
|---:|---:|---:|---:|---:|---|
| 0 | 234552 | 4870903 | 4870903 | 3147 | 1.0 / 0.0 |
| 1 | 145745 | 2396023 | 2396023 | 3,616,000 | 1.0 / 0.0 |

## H100 cost at 131072

Each cell below gives **wall seconds / peak allocated GiB / peak reserved GiB** for one item and condition. Timers include dense prefill, selection, replay, greedy generation, per-step statistics, tokenizer decoding and synchronization. They exclude shared input setup, checkpoint loading and the final JSONL write. PyTorch peak memory includes any reference tensors retained for comparison. All 20 continuations reached EOS within the cap.

| Condition | Row 0 | Row 1 |
|---|---:|---:|
| Dense reference | 21.43 / 35.17 / 37.94 | 19.31 / 35.16 / 38.13 |
| All-visible replay | 19.71 / 35.18 / 37.94 | 19.39 / 35.16 / 38.14 |
| Snap Correct mask | 21.66 / 35.18 / 37.96 | 20.60 / 35.16 / 38.16 |
| Snap physical | 19.38 / 35.18 / 37.97 | 19.28 / 35.17 / 38.16 |
| Quest p8 gather | 21.16 / 35.18 / 37.99 | 21.07 / 35.17 / 38.18 |
| Quest p8 mask | 22.23 / 35.21 / 37.99 | 22.21 / 35.19 / 38.19 |
| Snap Blind | 21.54 / 35.21 / 38.00 | 21.49 / 35.19 / 38.19 |
| Snap Mismatched | 21.57 / 35.21 / 38.00 | 21.50 / 35.19 / 38.19 |
| Needle present | 21.65 / 35.21 / 38.00 | 21.78 / 35.19 / 38.19 |
| Needle removed | 21.11 / 35.21 / 38.00 | 22.33 / 35.19 / 38.19 |

The 20 arm/item timers sum to 420.39 seconds. Slurm charged 469 seconds on one H100 (0.1303 GPU-hours), including 48.61 seconds outside these timers. The 28-cell development panel still carries its 9.73 GPU-hour native timing proxy. QA-1 and multivalue or CWE must supply instrumented short- and long-output timings before updating the projection. [Current matrix and timing basis](../../archive/WORKSPACE_PLAN.md#matched-replay-run-matrix)

## Proposed qualification tolerances for author review

These proposals were made after the unscored pilot and before any formal Phase 2 scoring. They apply prospectively to all predeclared qualification items.

- Require exact agreement of model/input/prompt hashes, computed eligible/protected positions, matched budget counts and paired backend selections. Allow zero sparse budget violations. Record the actual page underfill and both dense Quest layers.
- For dense/all-visible, Snap physical/mask and Quest gather/mask require identical first token, complete greedy token sequence through stop, decoded answer and official per-item score in qualification. Compare Quest pages only at identical prefixes. Record every disagreement with its task, subset position, step and margin.
- For every common-prefix step require finite logit differences, maximum absolute difference at most **1.0** and vocabulary mean absolute difference at most **0.25**. The pilot maxima were 0.78125 and 0.18508, respectively. These coarse bounds provide an engineering check on shifts in numerical behavior. Any breach or discrete disagreement holds qualification for review.
- Require zero unresolved span/source or suffix alignment flags. For the NIAH ablation require at least one prespecified item with full visibility changing from 1 to 0 at matched occupancy and a correct answer becoming incorrect. Report first-token changes separately, including unchanged formatting tokens. Keep all prespecified items in the report.

The author decision on these tolerances precedes a separately previewed qualification submission. The four other E0 tasks are array indices 1 multikey-3, 2 multivalue, 3 CWE and 4 QA-1. The six-task development matrix additionally includes single-3. Official scored qualification across the five E0 tasks, formal development, and the native-versus-replay n=50 comparison remain pending. The fresh split remains sealed.

### Author decision after the smoke

On December 8 the authors amended and adopted the proposal above. Positions and budgets have zero tolerance. Output differences receive a strict reference-margin test, and finite logit threshold crossings trigger inspection. The four-task qualification array is pending separate submission approval. [Adopted qualification rules](../../docs/design/decisions.md)
