# Reproducing the RULER baselines

The team evaluated six native configurations on the same 3,900 RULER_50 examples. A clone contains the inference and evaluation code, the six effective run configurations, the paired predictions with accepted answers, and the two score tables for Figure 1. [Native protocol](../docs/design/BENCHMARK_AND_SCORING.md) · [Run configurations](../provenance/native_configs/) · [Results](../results/ruler_baselines/)

## Check the results on CPU

From the repository root, verify the source files and score the submitted predictions. The Python command needs Python 3.11 and PyYAML. All its scientific inputs are tracked in Git.

```bash
(cd baselines && sha256sum --check --quiet ../provenance/native_source.sha256)
python analysis/verify_ruler_baselines.py
```

On the project cluster, run the Python command in the project environment.

```bash
PROJECT_DIR="$PWD/baselines" REQUIRE_MODEL_PATH=0 \
  baselines/infra/hpc/python.sh "$PWD/analysis/verify_ruler_baselines.py"
```

The verifier reads each task's postprocessed predictions and reference answers, checks sample positions against the prepared benchmark manifest, applies NVIDIA's task-specific metric, and compares 468 cell scores and 36 length means with the tables. The deeper audit of prompt hashes and raw official exports is available separately. [Verifier](../analysis/verify_ruler_baselines.py) · [Prediction files](../results/ruler_baselines/predictions/) · [Source-export audit](../docs/design/BENCHMARK_AND_SCORING.md#verify-the-baseline-tables-from-source-exports)

## Reproduce native inference

Set `DATA_ROOT` to the absolute directory containing the prepared `<task>/<length>.jsonl` files. The [benchmark manifest](../provenance/ruler50_manifest.json) records each file's digest and the selected rows in the official population. The baseline comparison uses the six lengths from 4K through 128K. For a separate copy of the inputs, extract the accompanying development data archive or obtain the prepared benchmark with dataset access. Set `MODEL_PATH` to the Qwen3-4B-Instruct-2507 checkpoint. [RULER_50 dataset](https://huggingface.co/datasets/VenusChenyy/RULER_50) · [Checkpoint](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) · [Checkpoint checksums](../provenance/model.sha256)

Examples for one task and length, from the repository root, with the project container available. Run prediction on an allocated GPU. Scoring uses the saved native outputs and CPU.

```bash
export DATA_ROOT=/absolute/path/to/RULER_50
export MODEL_PATH=/absolute/path/to/Qwen3-4B-Instruct-2507
experiments/baselines/run.sh predict quest8 niah_multikey_3 131072 quest8-multikey3-check
experiments/baselines/run.sh score   quest8 niah_multikey_3 131072 quest8-multikey3-check
```

`run.sh` accepts `fullkv`, `random`, `streaming`, `snapkv`, `quest8` and `quest16`. It sets the recorded per-task generation limits and method-specific flags, and writes predictions and official evaluations under `artifacts/ruler_baselines/<method>/<run-id>/`. Use the same task list, length list and run ID for prediction and evaluation. Use a distinct ID for a different run. The packaged Python entry points and the official evaluator can also be called directly from `baselines/` in an equivalent environment with explicit input and output paths. [Launcher and flags](../experiments/baselines/run.sh) · [Entrypoints by method](../docs/design/BENCHMARK_AND_SCORING.md#native-implementations-and-shared-settings)

The cluster launcher uses the external Singularity image and read-only `kvrouter` overlay. For a different installation set `SIF_PATH` and `OVERLAY_PATH` to their absolute paths and make the data and model visible inside the container. The environment used for the packaging checks reported Python 3.11.15, PyTorch 2.5.1+cu121, Transformers 4.57.6, Accelerate 1.14.0, NumPy 2.4.6, pandas 3.0.3 and PyYAML 6.0.3. [Runtime settings](../baselines/infra/hpc/config.sh)

The supporting gold diagnostic includes the three oracle entry points, token-selection and evidence-label logic, and the panel summarizer. To rerun it, supply explicit data, QA source-label, model, FullKV reference and output paths to the oracle runner. The paired compact results are already available for discussion. [Oracle code](../baselines/context_routing/oracle_ceiling/) · [QA label files at the source pin](https://github.com/VenusChen928/kv-compress-baselines/tree/6ea19a630660f57e2ecea036857adc89d2497b43/RULER/data/qa_sources) · [Diagnostic results](../results/gold_evidence/oracle_summary.md)

## Verification environment

The [complete CPU gate](../README.md#verify-on-cpu) runs in the pinned environment above with pytest 8.3.5. Use a full Git checkout with tags for the [layout check](../analysis/check_layout.py). The [compact package verifier](../analysis/verify_submission.py) also runs in the extracted archive without a Git checkout. It checks the two five-test families, exploratory pairs, numeric ledger, claims and public configuration hashes.

On the cluster, start one CPU shell from the repository root. The wrapper changes to the baseline directory, so return to the checkout before running the commands.

```bash
export STUDY_ROOT="$PWD" PROJECT_DIR="$PWD/baselines" REQUIRE_MODEL_PATH=0
baselines/infra/hpc/run.sh --no-nv bash
cd "$STUDY_ROOT"
```

If pytest is absent from the read-only overlay, install it into a local directory in that shell with `python -m pip install --target "$PWD/artifacts/test-deps" pytest==8.3.5` and run `export PYTHONPATH="$PWD/artifacts/test-deps"`. Set `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1` for serial CPU work. Run `make -C paper check` from the host using the [paper wrapper](../paper/README.md), or use `PAPER_CONTAINER=1` with the documented dependencies available inside the container.

The [native source inventory](../provenance/native_source.sha256) pins the baseline implementation. [Input and export checksums](../provenance/ruler_baseline_inputs.sha256) identify the recorded runs. Confirmation outcomes are included in the [corrected results](../results/gold_evidence/correction/primary/confirmation/). The [redacted configurations](../provenance/run_configs/) and [registry](../provenance/runs/registry.tsv) record inputs and code revisions at execution time. Keep private logs, model weights and raw prompts outside distributed packages.

## Maintainer checks

Set `PRIVATE_ACCOUNT_FILE` to a file outside the repository containing only the original account value. From the repository root, verify the registry hashes by restoring the value in memory. The Git scan must find zero matches.

```bash
export SLURM_ACCOUNT="$(cat "$PRIVATE_ACCOUNT_FILE")"
python analysis/verify_run_configs.py --restore
if git grep -qF "${SLURM_ACCOUNT:?empty account}" HEAD --; then
  echo "Account found in HEAD" >&2
  exit 1
else
  test "$?" -eq 1
fi
unset SLURM_ACCOUNT
```
