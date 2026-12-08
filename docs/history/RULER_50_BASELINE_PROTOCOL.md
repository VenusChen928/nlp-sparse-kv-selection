# RULER_50 Baseline Reproduction Protocol

This file is the canonical protocol for reproducing RULER_50 baselines in this
repository. A future agent should be able to add, run, repair, and evaluate a
new baseline by following this document without extra prompt context.

## Goal

Compare KV-cache or prompt-token compression methods under one fixed RULER
setting. A method may change how prompt tokens or KV positions are kept,
dropped, or compressed. It must not change the benchmark, prompt construction,
model/generation setting, result layout, or official evaluation path unless the
run is explicitly declared as a different experiment.

## Fixed Experiment Contract

Use these settings for all comparable baselines:

```text
benchmark root: RULER/data/RULER_50
data layout: task_first, <task>/<context_length>.jsonl
tasks: 13
context lengths: 4096,8192,16384,32768,65536,131072
samples per task/length: 50
total rows per complete baseline: 3900
model: Qwen/Qwen3-4B-Instruct-2507
local model path: /scratch/$USER/models/Qwen3-4B-Instruct-2507
prompt mode: chat_with_answer_prefix
generation: greedy, do_sample=False
torch dtype: bfloat16
attention implementation: sdpa
formal score source: NVIDIA/RULER official evaluate.py output
```

### 256K extension contract

The six-length/3900-row contract above remains frozen for historical baseline
comparability. The optional 256K extension adds `262144` for the same 13 tasks,
creating 13 additional files and 650 additional benchmark rows. A seven-length
run therefore has 91 files and 4550 rows; a 256K-only run has 13 files and 650
rows. Do not silently mix these totals with the standard six-length reports.

NVIDIA's published/default RULER grid ends at 131072, but its generator accepts
an integer `max_seq_length` and constructs examples to that budget. The local
extension must continue to use vendored commit
`38da79d79519ef87aa46ae804f838e1eab7f86d7`, unchanged `synthetic.yaml`, the
Qwen3 tokenizer, 500 samples, seed 42, and `stratified_midpoint` positions
`5,15,...,495`. Because the model's native window is exactly 262144 and the
inference protocol adds the Qwen chat scaffold, generation uses a 64-token
reserve (`max_seq_length=262080`) and records both nominal and effective limits
in provenance manifests.

Generate, merge, sample, and validate with:

```bash
RULER/data/official/tools/submit_official_generation_jobs.sh
infra/hpc/python.sh RULER/data/official/tools/merge_official_generation_manifests.py
infra/hpc/python.sh RULER/data/RULER_50/tools/prepare_ruler_benchmark.py --overwrite
infra/hpc/python.sh RULER/data/RULER_50/tools/validate_ruler_benchmark.py
RULER/data/RULER_50/tools/validate_qwen_chat_budget.sh
```

For an opt-in FullKV run, set `CONTEXT_LENGTHS=262144`; do not change the
six-length default in historical launch commands. Official evaluation of a
256K-only run must pass `--context-lengths 262144` to
`RULER/evaluation/run_eval.sh`, whose row-count checks are derived from the
requested tasks, lengths, and samples per length.

The selected FullKV NIAH reproduction panel uses the repository launcher:

```bash
fullkv/slurm/submit_ruler_256k_niah_fullkv.sh
```

Its default five-task order is `niah_single_2`, `niah_single_3`,
`niah_multikey_2`, `niah_multivalue`, and `niah_multiquery`. Set
`INCLUDE_MULTIKEY_3=1` for a six-task panel, or use an explicit comma-separated
`TASK_PANEL` for a separately identified supplemental run such as
`TASK_PANEL=niah_multikey_3`. Each task writes exactly one 50-row result file,
so the matching default evaluation must validate 5 files and 250 rows. Use the
timestamped submission environment with
`fullkv/evaluate_ruler_256k_niah_fullkv.sh` so the task list cannot drift between
inference and scoring. Never append a supplemental task to an already completed
run ID. `SUBMISSION_MODE=array` is reserved for a future H200 QoS where a
multi-member array has passed a real scheduling check.

Task order for Slurm arrays:

```text
0  niah_single_1
1  niah_single_2
2  niah_single_3
3  niah_multikey_1
4  niah_multikey_2
5  niah_multikey_3
6  niah_multivalue
7  niah_multiquery
8  vt
9  cwe
10 fwe
11 qa_1
12 qa_2
```

Official task-level generation budgets:

```text
default: 128
vt: 30
cwe: 120
fwe: 50
qa_1: 32
qa_2: 32
```

`parse_int_map()` merges these official defaults even when the raw CLI
`--max-new-tokens-map` string is empty. Config output must record the resolved
map as `max_new_tokens_resolved_map`, and every prediction row must record the
actual `max_new_tokens` used for that task. Do not infer the effective task
budget from the raw `max_new_tokens` fallback field alone.

Historical formal configs were metadata-only backfilled with the resolved map
after validating all prediction rows. Recheck or migrate a run with
`RULER/data/RULER_50/tools/backfill_generation_budget_config.py`; a completed
run has a sibling `.generation_budget_config_backfill.json` marker.

```bash
infra/hpc/python.sh \
  RULER/data/RULER_50/tools/backfill_generation_budget_config.py \
  --results-root <variant-results-root>/pred \
  --run-id <run_id> \
  --prediction-file-name <prediction_file> \
  --apply
```

Do not report runner-side sanity scores as final scores. Final numbers must come
from `RULER/evaluation/run_eval.sh`, which exports predictions and invokes the
vendored NVIDIA/RULER evaluator.

## Prompt Contract

Every baseline must construct prompts the same way:

```text
1. Read a RULER_50 JSONL row.
2. Use row["input"] as the prompt body.
3. Apply the Qwen chat template with add_generation_prompt=True.
4. Pass enable_thinking=False when the tokenizer supports it.
5. Append row["answer_prefix"] to the rendered prompt.
6. Generate only the continuation after that prefix.
```

Use:

```text
PROMPT_MODE=chat_with_answer_prefix
```

`answer_prefix` is part of the inference scaffold for RULER scoring. It should
be prefixed to the assistant answer before generation, and the generated `pred`
should contain only the continuation produced after that prefix. For compression
baselines, protect this scaffold from dropping/compression unless the experiment
is intentionally testing prompt-format corruption.

For drop-style baselines, keep:

```text
PROTECT_ANSWER_PREFIX=1
PROTECT_GENERATION_PROMPT_TOKENS=8
PROTECT_HEAD_TOKENS=16
PROTECT_TAIL_TOKENS=0
```

`PROTECT_HEAD_TOKENS=16` keeps an attention-sink anchor. `PROTECT_TAIL_TOKENS=0`
means there is no generic recent-token protection beyond the answer-prefix and
chat-generation scaffold protection above.

## Budget And Capacity Contract

Budget settings must be comparable across the six RULER lengths without
changing the prompt contract. Let:

```text
N = actual rendered prompt token count after chat templating and answer_prefix
r = requested compression ratio
q = requested retention ratio = 1 - r
C = effective retained prompt/KV positions
```

The primary relative-budget definition is:

```text
C = floor(N * q) = floor(N * (1 - r))
```

Budget resolution must use `N`, not the nominal RULER directory length. Chat
templating means the actual token count can differ from 4096, 8192, and so on.
Protected prompt/scaffold positions count inside `C`; they are not free tokens
added beyond the budget. A case must fail clearly if its requested budget
cannot contain all method-required and protocol-protected positions.

### Relative versus fixed budgets

Use relative compression for the primary cross-length comparison:

```text
compression_ratio = 0.50
retention_ratio = 0.50
effective capacity per case = floor(actual prompt tokens * 0.50)
```

This applies the same compression severity at every RULER length while allowing
absolute cache memory to grow with input length. It remains the foundational
budget for the completed InputDrop and KVDrop Ratio05 runs and is the default
for a new method unless its method-specific protocol explicitly defines
another primary budget.

Method-specific protocols may designate a separately named fixed-resource run
as their primary scientific result when the research question is fixed memory
under increasing length pressure. StreamingLLM PostPrefill currently uses
`cache_capacity=2048`. KVDrop now has both a historical relative-compression
0.50 run and a separately named fixed-capacity-2048 alignment run. InputDrop
remains relative-compression 0.50. Relative and fixed results must be reported
in separate budget groups rather than treated as equal-budget comparisons.

Use a fixed capacity only in a separately named fixed-resource experiment:

```text
C = min(requested_capacity, N)
effective compression ratio = 1 - C / N
```

A fixed capacity answers a different question: how quality changes when every
case has the same absolute KV-position limit. Because its effective compression
becomes more severe at longer RULER lengths, fixed-capacity results must not be
mixed with fixed-ratio results in one aggregate without an explicit breakdown.

### Cross-method budget mapping

Each method must map the common resolved capacity `C` to its own mechanism while
reporting the mapping:

```text
prompt-selection method: prefill at most C selected prompt positions
post-prefill KV method: retain C prompt KV positions after dense prefill
online bounded method: maintain at most C historical KV positions according to
                       its documented update timing
layer/head-adaptive method: allocate an equivalent total KV-element budget
```

Equal `C` controls retained prompt/KV storage, not total computation. Methods
may differ in whether removed tokens participate in prefill, whether full KV is
temporarily materialized, selection overhead, and whether decode grows or
maintains the cache. These differences must be recorded rather than hidden.

For methods with uniform token positions across all layers/heads, `C` is a
direct position count. For nonuniform layer/head/channel methods, normalize by
total retained KV elements:

```text
retained_kv_elements = sum over layers and KV heads of retained positions * head_dim * 2
kv_retention_ratio = retained_kv_elements / full_kv_elements
estimated_kv_bytes = retained_kv_elements * dtype_bytes
```

The factor `2` represents keys and values. A method-local protocol must define
any additional accounting needed for quantization, channel compression,
merging, or nonuniform head/layer layouts.

### Required budget metadata

Every new runner must store enough information to reconstruct its budget:

```text
budget_mode: relative_compression or fixed_capacity
input_tokens: N
compression_ratio_requested
retention_ratio_requested
cache_capacity_requested
active_budget / cache_capacity_actual: C
compression_ratio_actual
retention_ratio_actual
start/protected/recent allocations when applicable
cache_len_after_prefill
final_cache_len
prefill and decode budget/update semantics
estimated_kv_elements or bytes when positions are nonuniform
```

Config and summary JSONL files must include the requested budget and aggregate
actual capacities/ratios. Any change to ratio, capacity, allocation, protection,
chunk size, cache-update timing, or position handling requires a new `RUN_ID`.

### Budget experiment matrix

Budget experiments are staged so completed results can be reused without
mixing different resource questions:

| phase | budget mode | requested values | purpose |
|---|---|---|---|
| 0 | full | retention 1.00 | FullKV control and identity checks |
| 1 | relative | compression 0.50 | foundational equal-retention comparison |
| 2 | relative | retention 0.75, 0.50, 0.25 | relative quality-budget curve |
| 3 | fixed | explicitly named capacity | fixed-resource stress curve across lengths |

The completed InputDrop and KVDrop Ratio05 runs occupy Phase 1. KVDrop
Fixed2048 and StreamingLLM PostPrefill Fixed2048 are separately reported Phase
3 experiments. Candidate
future fixed capacities such as 4096, 8192, and 16384 are planning values, not
formal defaults; approve their scientific relevance and run memory/runtime
probes before submission. For `N <= C`, record full retention and zero effective
compression.

Use run names that expose the budget mode and value:

```text
qwen3_<method>_<variant>_cr50_ruler_formal_h100_<timestamp>
qwen3_<method>_<variant>_rr75_ruler_formal_h100_<timestamp>
qwen3_<method>_<variant>_cap2048_ruler_formal_h100_<timestamp>
```

Never reuse a `RUN_ID` across budget values or modes. A formal matrix cell is
complete only with 78 prediction files, 3900 `status=ok` rows, zero errors,
matching configuration metadata, and official evaluation output.

Report relative- and fixed-budget results in separate views. At minimum show
official score by task and RULER length; quality versus retention ratio;
quality versus absolute capacity; and quality drop from FullKV. Prefill peak
memory/latency and decode cache/latency are implementation diagnostics, not
deployment speedups unless the deployment path is implemented and validated.

## Current Baselines

| baseline | method | runner | prediction file |
|---|---|---|---|
| `fullkv` | no compression, full KV cache | `fullkv/run_ruler.py` | `FullKV.jsonl` |
| `inputdrop` | fixed-seed random block token dropping before prefill | `inputdrop/run_ruler.py` | `PromptDropInput.jsonl` |
| `kvdrop/ratio05` | post-prefill random-window KV drop, compression 0.5 | `kvdrop/ratio05/run_ruler.py` | `PostPrefillKVDrop.jsonl` |
| `kvdrop/fixed2048` | post-prefill random-window KV drop, capacity 2048 | `kvdrop/fixed2048/run_ruler.py` | `PostPrefillKVDrop.jsonl` |
| `quest` | query-aware page-sparse decode simulation with full KV retention | `quest/fixed2048/<prompt-decode-axis>/page{8,16}/run_ruler.py` | `QuestSimulation.jsonl` |
| `snapkv/fixed2048` | prompt-vote KV compression, capacity 2048 | `snapkv/fixed2048/run_ruler.py` | `SnapKVSimulation.jsonl` |

The default drop mechanism for `inputdrop` and KVDrop Ratio05 is deterministic
random block/window masking. KVDrop Fixed2048 uses the same candidate windows
and seed but replaces the ratio with an exact total capacity:

```text
DROP_MODE=random_window
DROP_RATIO=0.5
DROP_WINDOW_SIZE=128
DROP_SEED=42
RANDOM_MASK_SCOPE=case
```

```text
KVDrop Fixed2048: CACHE_CAPACITY=2048
```

`random_window` samples contiguous token/KV blocks from a non-overlapping
candidate grid. It is not periodic interval dropping.

## Repository Contracts

Shared reusable code lives under:

```text
RULER/pred_pipeline/     prompt rendering, model/tokenizer loading, IO, settings
RULER/evaluation/        export adapter and official-eval wrapper
```

Each baseline owns its method-specific code:

```text
<baseline>/
  README.md
  MECHANISM.md
  common/runner.py
  <variant-path>/run_ruler.py
  <variant-path>/slurm/run_ruler_task_h100.sbatch
```

Do not put method-specific compression logic inside `RULER/pred_pipeline`
unless it is genuinely shared by multiple baselines.

Prediction outputs must follow the leaf variant:

```text
<baseline>/<variant-path>/ruler_results/pred/<run_id>/<task>/<context_length>/<prediction_file>
<baseline>/<variant-path>/ruler_results/pred/<run_id>.config.jsonl
<baseline>/<variant-path>/ruler_results/pred/<run_id>.summary.jsonl
```

In generic commands below, `<variant-results-root>` means exactly
`<baseline>/<variant-path>/ruler_results`. It is never a shared parent result
directory.

Generated predictions, eval outputs, logs, archives, benchmark JSONL data, model
files, and optional third-party method libraries are ignored by Git.

## Data Checks

A complete local RULER_50 copy has:

```text
78 JSONL files = 13 tasks * 6 lengths
50 rows per file
3900 rows total
required row fields: task, input, outputs, answer_prefix, index
```

With the optional 256K extension present, the corresponding complete-copy
counts are `91` JSONL files and `4550` rows. The original 78 files remain
byte-for-byte frozen; the extension only adds `<task>/262144.jsonl`.

Before a formal run:

```bash
find RULER/data/RULER_50 -mindepth 2 -maxdepth 2 -name '*.jsonl' | wc -l
wc -l RULER/data/RULER_50/niah_single_1/4096.jsonl
```

Expected output: `78` files and `50` rows for the sampled file. If the data is
missing, rebuild it from local official-source files:

```bash
infra/hpc/python.sh RULER/data/RULER_50/tools/prepare_ruler_benchmark.py \
  --source-root RULER/data/official \
  --output-root RULER/data/RULER_50 \
  --samples-per-file 50 \
  --selection stratified_midpoint \
  --overwrite
```

### Stable result identity

Keep the prepared `RULER/data/RULER_50` JSONL files frozen. The upstream
`index` field is task-specific and is not a universal unique sample ID; the
vendored NIAH generator overwrites it with the answer's character offset, so
different rows can share one `index`.

Every new result record must add exactly these identity fields without changing
the benchmark row:

```text
source_row_position = zero-based row position in the current RULER_50 JSONL
record_uid = <task>:<context_length>:<source_row_position>:<index>
```

Use `RULER.pred_pipeline.io.read_jsonl_with_positions()` and
`make_record_uid()` rather than reimplementing identity in each baseline.
Before model loading, new strict runners should call
`preflight_positioned_rows()` on the positioned source rows. Duplicate
upstream indices are expected and reported; duplicate source positions or
record UIDs are fatal.
`--resume-skip-existing` must prefer `record_uid`; it may fall back to legacy
`case_name` only for historical records that do not yet contain a UID.
`case_name` remains descriptive method metadata and may participate in an
existing method's deterministic seed/salt, so identity migration must not
rename it or otherwise change inference behavior.

Historical metadata-only migration uses:

```bash
infra/hpc/python.sh \
  RULER/data/RULER_50/tools/backfill_record_identity.py \
  --results-root <variant-results-root>/pred \
  --run-id <run_id> \
  --prediction-file-name <prediction_file> \
  --apply
```

The tool validates all 78 files, source/result row order, references, and 3900
unique UIDs; it atomically adds only the two identity fields and writes a
`<run_id>.record_identity_backfill.json` completion marker. A second dry-run
must report `rows_requiring_change=0`. New runs write these fields natively and
must not require backfill.

Official-export alignment first uses `source_row_position`, so a repaired run
may be append-ordered even when its source indices repeat. Index-only
realignment is retained solely for legacy records without positioned identity.

Identity backfill completed on 2026-07-23 for the formal FullKV, InputDrop,
KVDrop, and StreamingLLM PostPrefill Fixed2048 runs documented in their result
manifests. This migration does not change prompts, masks, KV behavior,
predictions, sanity scores, or official evaluation outputs.

## Running Baselines

Submit every formal run directly as one native 13-element Slurm array. Export
one baseline-level `RUN_ID` before `sbatch`; each array element handles one
RULER task in the canonical order above.

FullKV:

```bash
RUN_ID=qwen3_fullkv_ruler_formal_h100_$(date -u +%Y%m%dT%H%M%SZ) \
  sbatch --array=0-12 fullkv/slurm/run_ruler_task_h100.sbatch
```

InputDrop:

```bash
RUN_ID=qwen3_inputdrop_rw128_dr50_h100_$(date -u +%Y%m%dT%H%M%SZ) \
DROP_MODE=random_window \
DROP_RATIO=0.5 \
DROP_WINDOW_SIZE=128 \
DROP_SEED=42 \
RANDOM_MASK_SCOPE=case \
PROTECT_HEAD_TOKENS=16 \
PROTECT_TAIL_TOKENS=0 \
PROTECT_ANSWER_PREFIX=1 \
  sbatch --array=0-12 inputdrop/slurm/run_ruler_task_h100.sbatch
```

KVDrop Ratio05:

```bash
kvdrop/ratio05/slurm/submit_formal_array.sh
```

KVDrop Fixed2048:

```bash
kvdrop/fixed2048/slurm/submit_formal_array.sh
```

StreamingLLM PostPrefill Fixed2048:

```bash
streamingLLM/postprefill/fixed2048/slurm/submit_formal_array.sh
```

The wrapper validates all inputs, submits native array `0-12`, and records the
shared `RUN_ID` plus task/job mapping. Direct `sbatch --array=0-12` remains
available through the adjacent `run_ruler_task_h100.sbatch`.

The Slurm wrappers default to the local HPC settings documented in the top-level
`README.md`. Override `PROJECT_DIR`, `MODEL_PATH`, `ENV_NAME`,
`SINGULARITY_DIR`, partition, or account when running on another cluster.

Use a new `RUN_ID` whenever any model, data, prompt, generation, drop, or method
parameter changes. Reusing a `RUN_ID` is only valid for repairing an interrupted
run with identical settings.

## Completion Checks

After inference, verify a complete baseline before evaluation:

```bash
infra/hpc/python.sh - <<'PY'
import json
from pathlib import Path

results_root = Path("<variant-results-root>")
run_id = "<run_id>"
prediction_file = "<prediction_file>"
root = results_root / "pred" / run_id
files = sorted(root.glob(f"*/*/{prediction_file}"))
rows = []
for path in files:
    rows.extend(json.loads(line) for line in path.open())
print("files", len(files))
print("rows", len(rows))
print("ok", sum(r.get("status") == "ok" for r in rows))
print("errors", sum(r.get("status") != "ok" for r in rows))
PY
```

Expected for a complete formal run:

```text
files: 78
rows: 3900
ok: 3900
errors: 0
```

If a task is incomplete, repair by resubmitting the same baseline, same `RUN_ID`,
same settings, and only the failed `RULER_TASK`. The runners support
`--resume-skip-existing`; do not change configuration during repair.

## Official Evaluation

Official evaluation is a post-processing step over completed prediction files.
Run it directly from the repository root through the method-agnostic wrapper:

```bash
RULER/evaluation/run_eval.sh \
  --results-root <variant-results-root>/pred \
  --run-id <run_id> \
  --prediction-file-name <prediction_file>
```

Do not substitute runner-side `score`, call a method-local evaluator, or invoke
an ad hoc reimplementation. `run_eval.sh` must call the vendored, unmodified
NVIDIA/RULER `scripts/eval/evaluate.py`. Evaluation is CPU-only and normally
runs directly in the active documented Python environment; do not submit a
Slurm or GPU job merely to work around a missing local dependency. If the user
explicitly requests scheduled evaluation or the documented platform requires
it, scheduling must be declared separately and must still call this wrapper.

Before evaluation, activate an environment providing `pandas`, `PyYAML`,
`tqdm`, and `nltk`. The wrapper performs this dependency preflight before
writing exports. A dependency failure is an environment failure, not permission
to change the evaluation path.

On the documented cluster, use the existing read-only Singularity environment
directly (no Slurm job and no GPU):

```bash
RULER/evaluation/run_eval_in_singularity.sh \
  --results-root <variant-results-root>/pred \
  --run-id <run_id> \
  --prediction-file-name <prediction_file>
```

This helper enters `/scratch/$USER/kv_baselines_env`, activates `kvrouter`, and
then delegates unchanged arguments to `run_eval.sh`. It is an environment
launcher, not a different evaluator. Override `PROJECT_DIR`, `ENV_NAME`,
`SINGULARITY_DIR`, `OVERLAY_PATH`, or `SIF_PATH` when needed.

Examples:

```bash
RULER/evaluation/run_eval.sh \
  --results-root fullkv/ruler_results/pred \
  --run-id <fullkv_run_id> \
  --prediction-file-name FullKV.jsonl

RULER/evaluation/run_eval.sh \
  --results-root inputdrop/ruler_results/pred \
  --run-id <inputdrop_run_id> \
  --prediction-file-name PromptDropInput.jsonl

RULER/evaluation/run_eval.sh \
  --results-root kvdrop/ratio05/ruler_results/pred \
  --run-id <kvdrop_run_id> \
  --prediction-file-name PostPrefillKVDrop.jsonl

RULER/evaluation/run_eval.sh \
  --results-root kvdrop/fixed2048/ruler_results/pred \
  --run-id <kvdrop_fixed2048_run_id> \
  --prediction-file-name PostPrefillKVDrop.jsonl
```

The wrapper performs three gated stages:

```text
1. export_predictions.py converts runner outputs to official RULER JSONL files
2. NVIDIA/RULER scripts/eval/evaluate.py computes official task scores
3. post-validation requires 3900 exported rows, 13 tasks, 300 rows per task,
   `problems=[]`, 13 official scores, and zero null predictions
```

Eval outputs are written under:

```text
<variant-results-root>/eval/<run_id>/
```

Use these files for reporting:

```text
official_scores.json
summary.csv
submission.csv
```

The exporter verifies row counts, `status=ok`, non-empty predictions, and
matching references. It also requires every result row's `source_row_position`
and `record_uid` to exactly match its frozen source row, making stable identity a
mandatory evaluation gate for every new baseline. If a repaired JSONL file has
valid rows but appended order,
the exporter can realign by unique `index`. It fails if indices are duplicated
or the source/result index sets differ.

An eval is complete only when all of the following exist and the wrapper exits
zero:

```text
export_manifest.json: total_rows=3900, 13 tasks, problems=[]
13 task JSONL files: 300 rows each
summary.csv: 13 task scores and Nulls=0/300 for every task
official_scores.json: 13 scores, all nulls=0/300
submission.csv and evaluate_stdout.log
```

Export-only output or a partially populated eval directory is not an official
result. Never report it after a dependency or evaluator failure; fix the active
environment and rerun the same wrapper command.

## Adding A New Baseline

### Workspace entrypoint convention

Use one placement rule across mechanism workspaces:

```text
<baseline>/common/runner.py
    complete shared RULER orchestration; never owns a formal result root

<baseline>/<mechanism>/run_ruler.py
    optional thin mechanism adapter when timing/semantics differ

<baseline>/<mechanism>/<variant-path>/run_ruler.py
    thin formal entrypoint that locks budget/hyperparameters and output root

<baseline>/<mechanism>/<variant-path>/slurm/
<baseline>/<mechanism>/<variant-path>/ruler_results/
    submission and generated artifacts for exactly that variant
```

Omit the mechanism level when the baseline has only one mechanism. A variant
path may encode more than one experiment dimension, for example
`fixed2048/full_prefill/page8`. A new budget or page-size workspace adds a new thin variant
entrypoint; it must not copy or modify the shared runner. A new mechanism may
add its own adapter. Formal Slurm scripts call the variant entrypoint, never
`common/runner.py` directly. Results exist only below the matching leaf variant
and must not be shared through a parent `ruler_results` directory.
Baselines with no configurable mechanism or experiment variant, such as
FullKV, may retain one top-level entrypoint and result root; once a second
variant is introduced they must adopt the layout above.

The interface boundary is strict:

- `common/runner.py` owns prompt construction, positioned-row preflight,
  identity, resume, generation limits, record schema, scoring diagnostics, and
  summary writing. It must not choose a formal output root or be called
  directly by a formal Slurm script.
- a mechanism adapter may select semantic timing such as `online` versus
  `postprefill`, but must not silently choose a budget;
- the leaf variant runner supplies its canonical output root and rejects the
  wrong budget/mode/hyperparameters in Python;
- the leaf Slurm wrapper repeats those fixed-setting checks before container or
  model startup and calls only the leaf runner;
- adding a sibling budget creates a sibling leaf runner/Slurm/result root and
  must not require edits to the shared runner;
- `--allow-protocol-overrides` is permitted only for explicitly named smoke or
  ablation runs. Formal workers must never pass it.

Formal shared settings come from `RULER.pred_pipeline.official_settings` and
the shared helpers rather than copied constants wherever a helper exists. In
particular, resolve the per-task generation map with `parse_int_map()`, retain
source positions with `read_jsonl_with_positions()`, call
`preflight_positioned_rows()` before loading the model, and build identity with
`make_record_uid()`. A formal config must record the resolved generation map,
strict-protocol status, identity schema, mechanism variant, leaf workspace
variant, and requested/realized budget.

Quest additionally treats the prompt/decode boundary as a named mechanism
axis. `full_prefill` tokenizes and prefills the entire unchanged rendered
prompt densely and locks suffix window 0. `question_sparse/fixed128` tokenizes
the complete prompt exactly once, then locks the final 128 token IDs as a
single-token Quest replay suffix. It must record
`first_generated_token_from_full_prefill_logits=false`. Page8 and page16 remain
sibling leaves with the same 2048-token active-attention budget; their run IDs
and result roots must never mix. The formal fixed128 protocol permits no
task-specific delimiter, character split, separate retokenization, or prompt
rewrite. `question_sparse/from_question_marker` is a separate formal sibling:
it searches the final task-specific marker in the canonical rendered prompt,
tokenizes the complete prompt exactly once with offset mapping, and starts
Quest at the first original token overlapping the marker. The suffix must be
1--128 tokens and must include the complete question, chat generation scaffold,
and answer prefix. Missing markers or suffixes over 128 are hard failures; no
character cap, separate retokenization, tail fallback, or prompt rewrite is
permitted. Marker tables stay variant-local and page8/page16 use isolated run
IDs and result roots.

Create:

```text
<newbaseline>/
  README.md
  MECHANISM.md
  common/runner.py
  <variant-path>/run_ruler.py
  <variant-path>/slurm/run_ruler_task_h100.sbatch
  <variant-path>/ruler_results/README.md
```

The new runner must:

```text
read RULER/data/RULER_50 in task_first layout
use build_ruler_prompt(..., prompt_mode="chat_with_answer_prefix")
load the fixed Qwen3 model unless explicitly running a new model experiment
use greedy generation and official max-new-token budgets
write one prediction JSONL per task/length
include status, index, pred, answers, prompt metadata, method metadata
support resume/repair without duplicating completed ok rows
write config and summary JSONL files
evaluate through RULER/evaluation/run_eval.sh
```

The new method may change only method-specific behavior, for example:

```text
prompt-token selection
KV-position selection
layer/head-specific cache handling
prefill-time compression
post-prefill compression
decode-time compression
method hyperparameters
```

Each new mechanism uses an independent top-level workspace. Its official-code
analysis, mechanism semantics, fidelity decisions, method-specific defaults,
variants, and implementation plan must be documented in a method-local Markdown
protocol. Third-party repositories may be cloned as ignored, pinned reference
sources, but they must not replace this protocol's prompt or evaluation
pipeline.

A simulation may use ordinary full attention when kernel/deployment fidelity is
outside the experiment's scope, but it must report the effective KV budget,
state its mechanism-fidelity level, and must not claim deployment speedups from
that simulation. Method-specific settings do not modify another baseline's
settings unless the fixed experiment contract itself is explicitly revised.

## Common Failure Modes

Missing `answer_prefix`:

```text
Scores, especially non-NIAH tasks, can collapse even when generations look
reasonable. Fix by using PROMPT_MODE=chat_with_answer_prefix.
```

Reporting sanity scores:

```text
Runner sanity scores are for debugging only. Report official eval outputs.
```

Using one generation limit for every task:

```text
Do not hard-code a uniform 64- or 128-token limit. Use the official task map:
default 128, VT 30, CWE 120, FWE 50, and QA 32.
```

Dropping answer scaffold:

```text
Drop/compression baselines must protect the answer prefix and chat generation
scaffold unless prompt-format corruption is the intended ablation.
```

Reusing a `RUN_ID` after changing settings:

```text
This can mix incompatible records during resume. Use a new RUN_ID for every new
configuration.
```

Calling a shared runner as a formal entrypoint:

```text
This bypasses leaf budget locks and can mix output roots. Formal Slurm scripts
must call the leaf variant run_ruler.py; common/runner.py is library code.
```

Keeping results above leaf variants:

```text
A parent ruler_results directory makes budget ownership ambiguous. Move results
to the matching leaf variant, migrate diagnostic paths without changing pred,
identity, or scores, and validate through the shared exporter.
```

Treating upstream `index` as unique:

```text
NIAH indices can repeat. Use source_row_position plus record_uid for identity,
resume, artifact naming, and repair; context_length_target is not a substitute
for stable row identity and is not required when equivalent length metadata is
already unambiguous.
```

Changing a budget by overriding only Slurm environment variables:

```text
The leaf Python runner must independently reject the wrong budget and method
hyperparameters. A shell-only check is insufficient for direct invocation.
```

Committing artifacts:

```text
Do not commit generated data, predictions, eval outputs, logs, models, caches,
or optional third-party method libraries. Check git status before committing.
```
