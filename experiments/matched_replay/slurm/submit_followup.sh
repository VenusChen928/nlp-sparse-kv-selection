#!/usr/bin/env bash
set -euo pipefail
root=$(git rev-parse --show-toplevel)
batch="$root/artifacts/matched-h100-20261210"
export PROJECT_DIR="$root/baselines"
py="$PROJECT_DIR/infra/hpc/python.sh"
case "${1:?use prepare or submit}" in
  prepare)
    exec "$py" "$root/experiments/matched_replay/followup.py" --input "$root/artifacts/inputs/fixed150-128k" --output "$batch"
    ;;
  submit)
    test -s "$batch/tasks.tsv"
    test "$(wc -l < "$batch/tasks.tsv")" -eq 29
    mkdir "$batch/dispatch-claim"
    receipt=$(sbatch --parsable --account="${SLURM_ACCOUNT:?set SLURM_ACCOUNT}" --partition=h100_tandon \
      --gres=gpu:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=128G --time=02:00:00 \
      --array='0-28%10' --chdir="$root" --job-name=kv-confirm-qa \
      --output="$batch/slurm_log/%A_%a.out" --error="$batch/slurm_log/%A_%a.err" \
      "$root/experiments/matched_replay/job.sh" "$root" "$batch/tasks.tsv")
    job=${receipt%%;*}
    [[ "$job" =~ ^[0-9]+$ ]]
    printf '%s\n' "$job" | tee "$batch/slurm_job_id"
    exec "$py" "$root/experiments/matched_replay/check_preview.py" "$batch/tasks.tsv" --submitted "$job"
    ;;
  *) exit 2 ;;
esac
