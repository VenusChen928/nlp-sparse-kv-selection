#!/bin/bash
set -euo pipefail

RESULTS_ROOT=""
RESULT_LAYOUT="run_first"
RUN_ID=""
DATA_ROOT="RULER/data/RULER_50"
OUTPUT_DIR=""
PREDICTION_FILE_NAME="FullKV.jsonl"
BENCHMARK="synthetic"
EVALUATE_SCRIPT="RULER/data/official/tools/nvidia_ruler_main_38da79d/scripts/eval/evaluate.py"
CONTEXT_LENGTHS="4096,8192,16384,32768,65536,131072"
TASKS="niah_single_1,niah_single_2,niah_single_3,niah_multikey_1,niah_multikey_2,niah_multikey_3,niah_multivalue,niah_multiquery,vt,cwe,fwe,qa_1,qa_2"
EXPECTED_SAMPLES_PER_LENGTH=50

usage() {
  cat <<'EOF'
Usage:
  RULER/evaluation/run_eval.sh \
    --results-root <baseline/ruler_results/pred> \
    --run-id <run_id>

Options:
  --data-root <path>              Default: RULER/data/RULER_50
  --result-layout <layout>        run_first (default) or task_first
  --output-dir <path>             Default: <ruler-results-root>/eval/<run_id>
  --prediction-file-name <name>   Default: FullKV.jsonl
  --benchmark <name>              Default: synthetic
  --evaluate-script <path>        Default: vendored NVIDIA/RULER evaluate.py
  --context-lengths <csv>         Default: standard 4K--128K six-length protocol
  --tasks <csv>                   Default: all 13 synthetic tasks
  --expected-samples-per-length N Default: 50
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --results-root)
      RESULTS_ROOT="$2"
      shift 2
      ;;
    --run-id)
      RUN_ID="$2"
      shift 2
      ;;
    --result-layout)
      RESULT_LAYOUT="$2"
      shift 2
      ;;
    --data-root)
      DATA_ROOT="$2"
      shift 2
      ;;
    --output-dir)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --prediction-file-name)
      PREDICTION_FILE_NAME="$2"
      shift 2
      ;;
    --benchmark)
      BENCHMARK="$2"
      shift 2
      ;;
    --evaluate-script)
      EVALUATE_SCRIPT="$2"
      shift 2
      ;;
    --context-lengths)
      CONTEXT_LENGTHS="$2"
      shift 2
      ;;
    --tasks)
      TASKS="$2"
      shift 2
      ;;
    --expected-samples-per-length)
      EXPECTED_SAMPLES_PER_LENGTH="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ -z "$RESULTS_ROOT" || -z "$RUN_ID" ]]; then
  usage >&2
  exit 1
fi

if [[ ! -f "$EVALUATE_SCRIPT" ]]; then
  echo "Missing official evaluator: $EVALUATE_SCRIPT" >&2
  exit 1
fi

# Fail before exporting anything when the active Python environment cannot run
# the vendored evaluator. The compatibility path supplies only the local NeMo
# and NLTK shims; pandas, PyYAML, and tqdm must come from the active environment.
PYTHONPATH="RULER/evaluation/compat:${PYTHONPATH:-}" python - <<'PY'
import importlib

required = ("nltk", "pandas", "yaml", "tqdm", "nemo")
missing = []
for module in required:
    try:
        importlib.import_module(module)
    except Exception as exc:
        missing.append(f"{module}: {type(exc).__name__}: {exc}")
if missing:
    raise SystemExit(
        "Official RULER eval dependency preflight failed. Activate the same "
        "documented evaluation environment, then rerun run_eval.sh.\n  "
        + "\n  ".join(missing)
    )
PY

if [[ -z "$OUTPUT_DIR" ]]; then
  results_parent=$(dirname "$RESULTS_ROOT")
  results_name=$(basename "$RESULTS_ROOT")
  if [[ "$results_name" == "pred" ]]; then
    OUTPUT_DIR="$results_parent/eval/$RUN_ID"
  else
    OUTPUT_DIR="$RESULTS_ROOT/eval/$RUN_ID"
  fi
fi

python RULER/evaluation/export_predictions.py \
  --results-root "$RESULTS_ROOT" \
  --result-layout "$RESULT_LAYOUT" \
  --run-id "$RUN_ID" \
  --data-root "$DATA_ROOT" \
  --output-dir "$OUTPUT_DIR" \
  --prediction-file-name "$PREDICTION_FILE_NAME" \
  --context-lengths "$CONTEXT_LENGTHS" \
  --tasks "$TASKS" \
  --expected-samples-per-length "$EXPECTED_SAMPLES_PER_LENGTH"

PYTHONPATH="RULER/evaluation/compat:${PYTHONPATH:-}" \
python "$EVALUATE_SCRIPT" \
  --data_dir "$OUTPUT_DIR" \
  --benchmark "$BENCHMARK" \
  | tee "$OUTPUT_DIR/evaluate_stdout.log"

python - "$OUTPUT_DIR" "$CONTEXT_LENGTHS" "$TASKS" "$EXPECTED_SAMPLES_PER_LENGTH" <<'PY'
import csv
import json
import sys
from pathlib import Path

output_dir = Path(sys.argv[1])
context_lengths = [item for item in sys.argv[2].split(",") if item]
expected_tasks = [item for item in sys.argv[3].split(",") if item]
samples_per_length = int(sys.argv[4])
expected_rows_per_task = len(context_lengths) * samples_per_length
expected_total_rows = len(expected_tasks) * expected_rows_per_task
summary_candidates = [output_dir / "summary.csv"]
if len(expected_tasks) == 1:
    # The unmodified NVIDIA/RULER evaluator uses a task-qualified filename
    # when exactly one task is present.
    summary_candidates.insert(0, output_dir / f"summary-{expected_tasks[0]}.csv")
summary_csv = next((path for path in summary_candidates if path.is_file()), None)
if summary_csv is None:
    expected_names = ", ".join(path.name for path in summary_candidates)
    raise SystemExit(f"Missing official summary CSV; expected one of: {expected_names}")
manifest_path = output_dir / "export_manifest.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
if manifest.get("problems"):
    raise SystemExit(f"Export manifest contains problems: {manifest['problems']}")
if manifest.get("total_rows") != expected_total_rows:
    raise SystemExit(
        f"Expected {expected_total_rows} exported rows, got {manifest.get('total_rows')}"
    )
if len(manifest.get("tasks", [])) != len(expected_tasks):
    raise SystemExit(
        f"Expected {len(expected_tasks)} exported tasks, got {len(manifest.get('tasks', []))}"
    )
if any(task.get("rows") != expected_rows_per_task for task in manifest["tasks"]):
    raise SystemExit(
        f"Each official task export must contain exactly {expected_rows_per_task} rows"
    )

rows = list(csv.reader(summary_csv.open(newline="")))
if len(rows) < 4:
    raise SystemExit(f"Unexpected official summary format: {summary_csv}")

tasks = rows[1][1:]
scores = rows[2][1:]
nulls = rows[3][1:]
if tasks != expected_tasks:
    raise SystemExit(
        f"Official eval task order differs: expected {expected_tasks}, got {tasks}"
    )
payload = {
    "source": f"NVIDIA/RULER scripts/eval/evaluate.py {summary_csv.name}",
    "scores": {},
}
for task, score, null in zip(tasks, scores, nulls):
    expected_null = f"0/{expected_rows_per_task}"
    if null != expected_null:
        raise SystemExit(f"Official eval has null predictions for {task}: {null}")
    payload["scores"][task] = {"score": float(score), "nulls": null}

if len(payload["scores"]) != len(expected_tasks):
    raise SystemExit(
        f"Expected scores for {len(expected_tasks)} tasks, got {len(payload['scores'])}"
    )

(output_dir / "official_scores.json").write_text(
    json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)
print(f"wrote {output_dir / 'official_scores.json'}")
print(
    f"official_eval_validation=passed rows={expected_total_rows} "
    f"tasks={len(expected_tasks)} nulls=0"
)
PY
