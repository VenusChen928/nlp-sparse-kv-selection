# RULER_50 results and experimental protocols

## Phase 1 results

The team completed six baseline configurations across 13 tasks and six context lengths from 4K to 128K. Sparse methods used their native fixed-2048 protocols. FullKV had unrestricted access. The first Results section and Figure 1 use the following records.

| Question | Record |
|---|---|
| How did each configuration perform on a particular task and length? | [Cell scores](../analysis/tables/phase1_ruler50_by_task_length.csv), 50 examples per row |
| How did performance change with length? | [Length summary](../analysis/tables/phase1_ruler50_by_length.csv), an equal-weight mean across 13 tasks and 650 examples per row |
| What did different methods answer on the same example? | [Predictions by task](../analysis/baseline_predictions/), 300 examples per task, with accepted answers and six postprocessed predictions |
| What happened when gold evidence was made visible? | [Gold diagnostic](../analysis/diagnostics/gold_oracle_summary.md), including mask/reprefill comparisons with identical selections and generation-limit counts |
| Which configuration and source records produced a score? | [Native configurations](../provenance/native_configs/) keyed by run ID, [source checksums](../provenance/phase1_ruler50.sha256) and the [table builder](../analysis/export_phase1_ruler.py) |

The table builder checks sample identity, references and input content against RULER_50. It applies the official metric at each length and verifies each task's pooled score against NVIDIA/RULER's `summary.csv`. The latter aggregates six lengths, so use the cell table for a 128K result.

For paired analysis, read the task CSVs with a CSV reader that handles quoted fields and embedded newlines. Each row includes the task, context length, zero-based row in RULER_50 (`subset_position`), zero-based row in the 500-example pool (`official_pool_position`), upstream `source_index`, input SHA-256, JSON reference list and six model predictions. NIAH indices can repeat. Use task, length and subset position to join records, then verify the upstream index and input hash. In an official export, `others.source_row_position` identifies the row in the prepared subset. The benchmark manifest maps it to the source population.

## Native implementations and shared settings

The [baseline protocol](../docs/history/RULER_50_BASELINE_PROTOCOL.md) is a byte-for-byte copy from the pinned source commit. Each link below opens the corresponding baseline entry point at that commit.

| Configuration | Entry point |
|---|---|
| FullKV | [Full-cache generation](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/fullkv/run_ruler.py) |
| Random KV Drop | [Fixed-2048 drop](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/kvdrop/fixed2048/run_ruler.py) |
| StreamingLLM | [Post-prefill fixed-2048 retention](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/streamingLLM/postprefill/fixed2048/run_ruler.py) |
| SnapKV | [Fixed-2048 selection](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/snapkv/fixed2048/run_ruler.py) |
| Quest | [Page size 8](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/quest/fixed2048/full_prefill/page8/run_ruler.py) · [Page size 16](https://github.com/VenusChen928/kv-compress-baselines/blob/6ea19a630660f57e2ecea036857adc89d2497b43/quest/fixed2048/full_prefill/page16/run_ruler.py) |

| Component | Contract |
|---|---|
| Development | Read `RULER/data/RULER_50/<task>/<length>.jsonl` and its manifest. Each standard cell samples positions 5, 15, …, 495 in the official 500-example pool. Use the prepared files throughout. |
| Confirmation | Create a separate identity manifest from `RULER/data/official/` for the fresh 150. Record source hashes, positions and IDs. Score development and confirmation separately. |
| Model | Qwen3-4B-Instruct-2507, BF16, greedy decoding, SDPA where applicable. The [model manifest](../provenance/model.sha256) pins checkpoint shards, index, generation configuration and tokenizer files as observed at handoff. The native run configurations record the model path used for each run. |
| Prompt and output caps | Use `RULER/pred_pipeline/inference.py::build_ruler_prompt` with `chat_with_answer_prefix`. Keep the Qwen scaffold and true answer prefix. Score the generated continuation. The caps in `official_settings.py` are 128 by default, 30 for VT, 120 for CWE, 50 for FWE and 32 for QA. |
| Evaluation | Use `RULER/evaluation/export_predictions.py`, `RULER/evaluation/run_eval.sh` and the pinned NVIDIA evaluator. Specify the data, results and output roots for the split. Check 50 or 150 rows per cell as appropriate. |
| Environment | Use the pinned `kvrouter` container and source commit. Its launcher changes directory to the upstream root. Pass absolute paths to project programs and outputs. Resolve code, source data and model weights through the [source manifest](../provenance/upstream.json). |

## Phase 2 protocol

Record `protocol=unified_replay`. Process the true question and scaffold densely, crop and replay the final prompt token under the visibility mask, preserve original RoPE positions, and reserve space for generated KV. Record the chosen reserve and numerical tolerances before E0. E1, E2, E3 and E5 each use a matched reference qualified under E0. The Phase 1 results describe the native policies and provide the observations these interventions investigate. [Study design](FINAL_PROJECT_PLAN.md)

## Verify the Phase 1 tables from source exports

The published CSVs can be read directly from a clone. To verify or regenerate them from the saved official exports, run these commands from the project root on a host with the source assets. Rebuilding the tables is a CPU operation. The last line independently checks the model files.

```bash
STUDY_ROOT="$PWD"
LEGACY_ROOT=/scratch/yc7009/projects/kv_baselines
MODEL_ROOT=/scratch/yc7009/models/Qwen3-4B-Instruct-2507
PROJECT_DIR="$LEGACY_ROOT" "$LEGACY_ROOT/infra/hpc/python.sh" "$STUDY_ROOT/analysis/export_phase1_ruler.py" --legacy-root "$LEGACY_ROOT"
(cd "$MODEL_ROOT" && sha256sum -c "$STUDY_ROOT/provenance/model.sha256" --quiet)
```

On another host, set the three paths to the project checkout, pinned source checkout and model directory. Some native evaluation exports and prepared JSONLs are stored outside Git. To verify the full chain, restore the relative paths and validate them against the Phase 1 checksum manifest.
