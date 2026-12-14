#!/usr/bin/env bash
# Preview writes verified configs. Only the separate submit command calls sbatch.
set -euo pipefail
study=$(cd "$(dirname "$0")/../../.." && pwd)
mode=${1:?use preview or submit}; stage=${2:?use pilot or panel}
batch=${3:?unique E0 batch ID}; data=${4:?absolute RULER_50 root}
model=${5:?absolute checkpoint root}; output=${6:?absolute artifacts root}
[[ "$mode" == preview || "$mode" == submit ]]
[[ "$batch" =~ ^e0-[a-z0-9_-]+$ && "$output" == "$study/artifacts" ]]
tasks=(niah_multikey_2 niah_multikey_3 niah_multivalue cwe qa_1)
case "$stage" in
  pilot) indices=(0); array='0'; experiment='E0 smoke' ;;
  panel) indices=(1 2 3 4); array='1-4%2'; experiment='E0 qualification' ;;
  *) exit 2 ;;
esac
export PROJECT_DIR="$study/baselines" MODEL_PATH="$model"
source "$PROJECT_DIR/infra/hpc/config.sh"
dir="$output/$batch-$stage"
if [[ "$mode" == preview ]]; then
  mkdir "$dir"
  mkdir "$dir/slurm_log"
  for i in "${indices[@]}"; do
    id="$batch-${tasks[i]}"
    "$PROJECT_DIR/infra/hpc/python.sh" "$study/experiments/matched_replay/preflight.py" "${tasks[i]}" "$id" \
      --experiment "$experiment" --data "$data" --model "$model" --output "$output/$id" | tee "$dir/preview-$i.log"
    printf '%s\t%s\t%s\n' "$i" "${tasks[i]}" "$output/$id/config.json" >> "$dir/tasks.tsv"
  done
  sha256sum "$dir/tasks.tsv" > "$dir/review.sha256"
  for i in "${indices[@]}"; do sha256sum "$output/$batch-${tasks[i]}/config.json" >> "$dir/review.sha256"; done
  echo "Preview only. Report these settings to the authors before submitting."
  echo "array=$array gpu=H100 account=<slurm-account> partition=h100_tandon cpus=8 mem=128G time=02:00:00"
  cat "$dir/tasks.tsv" "$dir/review.sha256"
  exit
fi
sha256sum -c "$dir/review.sha256"
# The creation is exclusive even if two shells attempt to dispatch the preview.
# A failed submission leaves the claim for reconciliation with Slurm accounting.
[[ $(wc -l < "$dir/tasks.tsv") == "${#indices[@]}" ]]
for i in "${indices[@]}"; do
  cfg="$output/$batch-${tasks[i]}/config.json"
  jq -e --arg account "${SLURM_ACCOUNT:?set SLURM_ACCOUNT}" --argjson i "$i" --arg task "${tasks[i]}" --arg data "$data" --arg model "$model" --arg exp "$experiment" \
    '.experiment==$exp and .array_index==$i and .task==$task and .gpu=="h100:1" and .partition=="h100_tandon"
     and .account==$account and .data_root==$data and .model_root==$model
     and .time_limit=="02:00:00" and .cpus_per_task==8 and .host_memory_gib==128' "$cfg" >/dev/null
  "$PROJECT_DIR/infra/hpc/python.sh" "$study/experiments/matched_replay/check_preview.py" "$cfg"
done
mkdir "$dir/dispatch-claim"
job=$(sbatch --parsable --account="${SLURM_ACCOUNT:?set SLURM_ACCOUNT}" --partition=h100_tandon --gres=gpu:1 \
  --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=128G --time=02:00:00 --job-name="$batch-$stage" \
  --array="$array" --chdir="$study" --output="$dir/slurm_log/%A_%a.out" --error="$dir/slurm_log/%A_%a.err" \
  "$study/experiments/matched_replay/job.sh" "$study" "$dir/tasks.tsv")
printf '%s\n' "$job" | tee "$dir/slurm_job_id"
"$PROJECT_DIR/infra/hpc/python.sh" "$study/experiments/matched_replay/check_preview.py" --submitted "${job%%;*}" "$dir/tasks.tsv"
