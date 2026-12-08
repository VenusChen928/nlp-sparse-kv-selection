# E0 matched-replay qualification · December 8, 2026

**Interim status.** Five H200 jobs were cancelled while pending, following the authors’ request for a conversational configuration report before submission. Slurm accounting reports zero elapsed time and no allocated GPUs for each job. The registry retains these attempts. Production qualification and H100 timing await an approved submission.

## Prespecified gates

The alignment commit `2f911ca` preceded implementation, inference and scoring. The production comparisons require identical FullKV greedy token sequences, identical per-head selections on backend parity checks, exact decoded answer and official item-score agreement on each backend pair, and equal realized per-head occupancy between the paired sparse arms. A common-prefix absolute vocabulary-logit maximum above 1.0 or a vocabulary mean above 0.15 on any step requires review. The ablation check requires at least one changed first token or decoded answer across the predetermined NIAH items. Each sparse layer/query head may see at most 1,920 prompt positions and 2,048 positions in total. [Alignment and tolerances](../ALIGNMENT.md)

## Run provenance

Use seed 42, BF16 greedy Qwen3-4B-Instruct-2507 with the same tokenizer, and the true chat prompt with answer prefix. The five job configs pin the 10 checkpoint files, five prepared cell hashes, official evaluation code and replay source at `37721bd1bde3262723102e70a637abd2ce42a99f`. The RULER_50 manifest SHA-256 is `f20eba7a498551cb2a12b5b803d3860383cdb5cb541ab4b0f6fd5cbc663141a9`. Each preflight printed its resolved configuration and passed the alignment diff and input checks. The registry gives the complete config SHA-256 and artifact directory per run. [Registry](../../runs/registry.tsv) · [Model manifest](../../provenance/model.sha256)

| Development task | Run ID | Slurm job |
|---|---|---:|
| niah_multikey_2 | e0-mk2-01 | 25996097 |
| niah_multikey_3 | e0-mk3-01 | 25996128 |
| niah_multivalue | e0-mv-01 | 25996126 |
| cwe | e0-cwe-01 | 25996127 |
| qa_1 | e0-qa1-01 | 25996125 |

## Reduced-size checks

Six tests passed in the pinned CPU container. Three fixtures cover full-span visibility, half-open intervals, token coverage, per-layer means, the union reference and rejection of duplicate positions. In the fragmented fixture the union covers the full target, half the individual layer/head pairs do, and mean token coverage is 0.75. The application tests cover per-query-head mask/gather with distinct GQA head selections, identical evictions for gold/random exchanges, and matched valid p8/p16 occupancy for all 16 possible final block lengths. [Visibility fixtures](../../tests/test_e0_visibility.py) · [Application fixtures](../../tests/test_e0_application.py)

## Cost baseline

The amended 25-cell development matrix has a pre-E0 proxy of 8.62 single-GPU hours from the historical native runs. The production estimate will use each task and arm's measured per-item wall time including instrumentation. [Amendment and timing basis](../../protocol/decisions.md)

## Completed input checks

The independent CPU inspection used the five registered input configs and the pinned tokenizer on rows 0–4. All 25 decoded target/distractor audits passed the structural checks. The two multikey-2 generation rows had matched scoring suffix lengths of 42 and 36 tokens across Correct, Blind and Mismatched. On the first row the true key was `idiotic-muscatel`, the neutral key was `neutral-x-x-x-x-x`, and the in-context donor was `icky-vegetarianism`. Each appeared in both respective private suffix locations. All four values were recovered on each multivalue item, all five UUID targets decoded intact, and all five QA rows matched a gold document. The complete decoded spans and printed suffixes are in `cpu_label_review.jsonl.gz` under each registered run directory.

Check 6 (evidence labels) and the construction portion of check 7 (suffixes) passed. The reduced-size unit tests for check 8 passed. Checks 1–5, the executed-generation portion of check 7, production visibility logging and the instrumented cost measurement remain pending. The list of production disagreements is unavailable until inference. No Phase 2 official item scores or production parity claims follow from these cancelled requests.
