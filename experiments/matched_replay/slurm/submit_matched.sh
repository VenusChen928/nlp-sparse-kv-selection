#!/usr/bin/env bash
# Review both arrays together. No Slurm action occurs in preview mode.
set -euo pipefail
root=$(cd "$(dirname "$0")/../../.." && pwd)
campaign="$root/artifacts/matched-h100-20261208b"
export PROJECT_DIR="$root/baselines"
py="$PROJECT_DIR/infra/hpc/python.sh"
driver="$root/experiments/matched_replay/batch.py"
case "${1:?use preview or submit}" in
  preview) exec "$py" "$driver" preview ;;
  submit) ;;
  *) exit 2 ;;
esac

sha256sum -c "$campaign/review.sha256"
"$py" "$driver" check > "$campaign/dispatch_preflight.log"
mkdir "$campaign/dispatch-claim"
for stage in e0 dev; do
  dir="$campaign/$stage"
  dependency=()
  if [[ $stage == e0 ]]; then
    array='1-4%4'
  else
    array='0-27%6'
    dependency=(--dependency="afterok:$e0_id" --kill-on-invalid-dep=no)
  fi
  # Slurm accepts one initial time per array. Set per-element limits while
  # held, then release the development array with its master dependency intact.
  max_time=$(while IFS=$'\t' read -r idx task cfg; do jq -r .time_limit "$cfg"; done < "$dir/tasks.tsv" | sort | tail -1)
  receipt=$(sbatch --parsable --hold "${dependency[@]}" --account="${SLURM_ACCOUNT:?set SLURM_ACCOUNT}" \
    --partition=h100_tandon --gres=gpu:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=128G \
    --time="$max_time" --array="$array" --chdir="$root" --job-name="kv-matched-$stage" \
    --output="$dir/slurm_log/%A_%a.out" --error="$dir/slurm_log/%A_%a.err" \
    "$root/experiments/matched_replay/job.sh" "$root" "$dir/tasks.tsv")
  job=${receipt%%;*}
  [[ $job =~ ^[0-9]+$ ]]
  printf '%s\n' "$job" > "$dir/slurm_job_id"
  if [[ $stage == e0 ]]; then e0_id=$job; else dev_id=$job; fi
  while IFS=$'\t' read -r idx task cfg; do
    limit=$(jq -r .time_limit "$cfg")
    scontrol update JobId="${job}_${idx}" TimeLimit="$limit"
  done < "$dir/tasks.tsv"
done
for stage in e0 dev; do
  "$py" "$driver" registered --stage "$stage" --job "$(cat "$campaign/$stage/slurm_job_id")"
done
scontrol release "$dev_id"
scontrol release "$e0_id"
printf 'E0=%s development=%s dependency=afterok:%s\n' "$e0_id" "$dev_id" "$e0_id"
