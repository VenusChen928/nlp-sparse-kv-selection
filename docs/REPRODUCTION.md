# Reproducing the RULER baselines

The team evaluated six native configurations on the same 3,900 RULER_50 examples. A clone contains the inference and evaluation code, the six effective run configurations, the paired predictions with accepted answers, and the two score tables for Figure 1. [Native protocol](../protocol/BENCHMARK_AND_SCORING.md) · [Run configurations](../provenance/native_configs/) · [Results](../results/ruler_baselines/)

## Check the results on CPU

From the repository root, verify the source files and score the submitted predictions. The Python command needs Python 3.11 and PyYAML. All its scientific inputs are tracked in Git.

```bash
(cd src/native && sha256sum --check --quiet ../../provenance/native_source.sha256)
python analysis/verify_ruler_baselines.py
```

On the project cluster, run the Python command in the project environment:

```bash
PROJECT_DIR="$PWD/src/native" REQUIRE_MODEL_PATH=0 \
  src/native/infra/hpc/python.sh "$PWD/analysis/verify_ruler_baselines.py"
```

The verifier reads each task's postprocessed predictions and reference answers, checks sample positions against the prepared benchmark manifest, applies NVIDIA's task-specific metric, and compares 468 cell scores and 36 length means with the tables. The deeper audit of prompt hashes and raw official exports is available separately. [Verifier](../analysis/verify_ruler_baselines.py) · [Prediction files](../results/ruler_baselines/predictions/) · [Source-export audit](../protocol/BENCHMARK_AND_SCORING.md#verify-the-baseline-tables-from-source-exports)

## Reproduce native inference

Set `DATA_ROOT` to the absolute directory containing the prepared `<task>/<length>.jsonl` files. The [benchmark manifest](../provenance/ruler50_manifest.json) records each file's digest and the selected rows in the official population. The baseline comparison uses the six lengths from 4K through 128K. For a separate copy of the inputs, extract the accompanying development data archive or obtain the prepared benchmark with dataset access. Set `MODEL_PATH` to the Qwen3-4B-Instruct-2507 checkpoint. [RULER_50 dataset](https://huggingface.co/datasets/VenusChenyy/RULER_50) · [Checkpoint](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) · [Checkpoint checksums](../provenance/model.sha256)

Examples for one task and length, from the repository root, with the project container available. Run prediction on an allocated GPU. Scoring uses the saved native outputs and CPU.

```bash
export DATA_ROOT=/absolute/path/to/RULER_50
export MODEL_PATH=/absolute/path/to/Qwen3-4B-Instruct-2507
experiments/ruler_baselines/run.sh predict quest8 niah_multikey_3 131072 quest8-multikey3-check
experiments/ruler_baselines/run.sh score   quest8 niah_multikey_3 131072 quest8-multikey3-check
```

`run.sh` accepts `fullkv`, `random`, `streaming`, `snapkv`, `quest8` and `quest16`. It sets the recorded per-task generation limits and method-specific flags, and writes predictions and official evaluations under `artifacts/ruler_baselines/<method>/<run-id>/`. Use the same task list, length list and run ID for prediction and evaluation. Use a distinct ID for a different run. The packaged Python entry points and the official evaluator can also be called directly from `src/native/` in an equivalent environment with explicit input and output paths. [Launcher and flags](../experiments/ruler_baselines/run.sh) · [Entrypoints by method](../protocol/BENCHMARK_AND_SCORING.md#native-implementations-and-shared-settings)

The cluster launcher uses the external Singularity image and read-only `kvrouter` overlay. For a different installation set `SIF_PATH` and `OVERLAY_PATH` to their absolute paths and make the data and model visible inside the container. The environment used for the packaging checks reported Python 3.11.15, PyTorch 2.5.1+cu121, Transformers 4.57.6, Accelerate 1.14.0, NumPy 2.4.6, pandas 3.0.3 and PyYAML 6.0.3. [Runtime settings](../src/native/infra/hpc/config.sh)

The supporting gold diagnostic includes the three oracle entry points, token-selection and evidence-label logic, and the panel summarizer. To rerun it, supply explicit data, QA source-label, model, FullKV reference and output paths to the oracle runner. The paired compact results are already available for discussion. [Oracle code](../src/native/context_routing/oracle_ceiling/) · [QA label files at the source pin](https://github.com/VenusChen928/kv-compress-baselines/tree/6ea19a630660f57e2ecea036857adc89d2497b43/RULER/data/qa_sources) · [Diagnostic results](../results/gold_evidence/oracle_summary.md)

## Source provenance and submission

`src/native/` contains ordinary Git files exported from the commit in the [source manifest](../provenance/upstream.json). The [source inventory](../provenance/native_source.sha256) records each file's path and SHA-256. The pin identifies the implementation supplied with this project. Each result has its own native run ID, configuration and [input/export checksums](../provenance/ruler_baseline_inputs.sha256). NVIDIA's evaluator retains its [license](../src/native/RULER/data/official/tools/nvidia_ruler_main_38da79d/LICENSE).

Treat the snapshot as fixed. Develop matched-replay code in `src/kv_selection/` and place its experiment settings next to the relevant question in `experiments/`. If a future experiment needs another upstream file, read it from an explicit Git commit, record its path and digest, and review the change in this repository. The native code, protocols and result tables travel together in a source archive:

```bash
mkdir -p artifacts/submission
git archive --format=zip --prefix=nlp-sparse-kv-selection/ \
  --output="artifacts/submission/nlp-sparse-kv-selection-$(git rev-parse --short HEAD).zip" HEAD
```

The ZIP contains all tracked files at that revision, including subsequent experiment code and figures once committed. For offline score verification, the ZIP alone supplies the predictions and metric. For native inference, also provide the checkpoint and prepared inputs. The workspace's separate `artifacts/submission/ruler50-4k-128k-inputs.tar.gz` contains the 78 development JSONLs and their benchmark manifest. Extract it into an empty directory and point `DATA_ROOT` there. Its adjacent `.tar.gz.sha256` verifies the archive; `ruler50-4k-128k-inputs.sha256` verifies the extracted cells. Large inputs, original run logs and container images have separate storage. The repository and data bundle contain no fresh confirmation outcomes.
