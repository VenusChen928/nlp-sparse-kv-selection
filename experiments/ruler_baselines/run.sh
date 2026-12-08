#!/usr/bin/env bash
# Run or officially score a native RULER baseline configuration from this checkout.
set -euo pipefail

usage() {
  echo "Usage: experiments/ruler_baselines/run.sh {predict|score} {fullkv|random|streaming|snapkv|quest8|quest16} TASKS LENGTHS RUN_ID"
  echo "Pass comma-separated tasks and lengths, an absolute DATA_ROOT, and MODEL_PATH for prediction."
}
if [[ ${1:-} == --help ]]; then usage; exit 0; fi
if [[ $# != 5 ]]; then usage >&2; exit 2; fi
action=$1 method=$2 tasks=$3 lengths=$4 run_id=$5
if [[ ! $run_id =~ ^[a-zA-Z0-9_][a-zA-Z0-9._-]*$ ]]; then
  echo "Run ID must be a single directory name starting with a letter, digit or underscore." >&2
  exit 2
fi
study_dir=$(cd "$(dirname "$0")/../.." && pwd -P)
export PROJECT_DIR="$study_dir/src/native"
runner="$PROJECT_DIR/infra/hpc/run.sh"
run_dir="$study_dir/artifacts/ruler_baselines/$method/$run_id"
if [[ ${DATA_ROOT:-} != /* || ! -d ${DATA_ROOT:-} ]]; then
  echo "Set DATA_ROOT to the absolute directory containing the prepared RULER_50 task folders." >&2
  exit 2
fi

flags=()
case "$method" in
  fullkv)
    script=fullkv/run_ruler.py
    predictions=FullKV.jsonl ;;
  random)
    script=kvdrop/fixed2048/run_ruler.py
    predictions=PostPrefillKVDrop.jsonl
    flags=(--cache-capacity 2048 --drop-mode random_window --drop-window-size 128 --drop-seed 42
           --random-mask-scope case --protect-head-tokens 16 --protect-tail-tokens 0
           --protect-generation-prompt-tokens 8 --protect-answer-prefix) ;;
  streaming)
    script=streamingLLM/postprefill/fixed2048/run_ruler.py
    predictions=StreamingLLMPostPrefill.jsonl
    flags=(--cache-capacity 2048 --start-size 4 --position-shift --protect-generation-prompt-tokens 8) ;;
  snapkv)
    script=snapkv/fixed2048/run_ruler.py
    predictions=SnapKVSimulation.jsonl
    flags=(--token-budget 2048 --window-size 32 --kernel-size 5 --pooling avgpool) ;;
  quest8|quest16)
    page=${method#quest}
    script="quest/fixed2048/full_prefill/page$page/run_ruler.py"
    predictions=QuestSimulation.jsonl
    flags=(--token-budget 2048 --page-size "$page" --skip-layers 2 --minimum-selected-pages 3
           --simulation-backend metadata_gather --page-estimator quest_extrema --prompt-decode-axis full_prefill) ;;
  *) usage >&2; exit 2 ;;
esac

case "$action" in
  predict)
    if [[ ${MODEL_PATH:-} != /* || ! -d ${MODEL_PATH:-} ]]; then
      echo "Set MODEL_PATH to the absolute Qwen3-4B-Instruct-2507 checkpoint directory." >&2
      exit 2
    fi
    exec "$runner" python "$script" --model-path "$MODEL_PATH" --data-root "$DATA_ROOT" --data-layout task_first \
      --output-dir "$run_dir/pred" --run-id "$run_id" --context-lengths "$lengths" --datasets "$tasks" \
      --max-examples 50 --sample-selection first --prompt-mode chat_with_answer_prefix --seed 42 \
      --max-new-tokens-map default:128,vt:30,cwe:120,fwe:50,qa_1:32,qa_2:32 \
      --torch-dtype bfloat16 --attn-implementation sdpa --require-all-data-files --resume-skip-existing "${flags[@]}" ;;
  score)
    export REQUIRE_MODEL_PATH=0
    exec "$runner" --no-nv bash RULER/evaluation/run_eval.sh --results-root "$run_dir/pred" \
      --result-layout run_first --run-id "$run_id" --data-root "$DATA_ROOT" --output-dir "$run_dir/eval" \
      --prediction-file-name "$predictions" --tasks "$tasks" --context-lengths "$lengths" \
      --expected-samples-per-length 50 ;;
  *) usage >&2; exit 2 ;;
esac
