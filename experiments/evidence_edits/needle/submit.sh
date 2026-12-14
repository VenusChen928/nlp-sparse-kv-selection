#!/usr/bin/env bash
set -euo pipefail
root=$(git rev-parse --show-toplevel)
batch="$root/artifacts/e5-needle-h100-20261210"
exp="$root/experiments/evidence_edits/needle"
export PROJECT_DIR="$root/baselines"
py="$PROJECT_DIR/infra/hpc/python.sh"
case "${1:?use prepare or submit}" in
  prepare)
    exec "$py" "$exp/setup_run.py" --input /scratch/yc7009/projects/kv_baselines/RULER/data/RULER_50 --output "$batch"
    ;;
  submit)
    test "$(wc -l < "$batch/tasks.tsv")" -eq 2
    mkdir "$batch/dispatch-claim"
    receipt=$(sbatch --parsable --account="${SLURM_ACCOUNT:?set SLURM_ACCOUNT}" --partition=h100_tandon \
      --gres=gpu:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=128G --time=02:00:00 \
      --array='0-1%2' --chdir="$root" --job-name=kv-e5-needle \
      --output="$batch/slurm_log/%A_%a.out" --error="$batch/slurm_log/%A_%a.err" \
      "$exp/job.sh" "$root" "$batch/tasks.tsv")
    job=${receipt%%;*}
    [[ "$job" =~ ^[0-9]+$ ]]
    printf '%s\n' "$job" | tee "$batch/slurm_job_id"
    exec "$py" "$root/experiments/matched_replay/check_preview.py" "$batch/tasks.tsv" --submitted "$job"
    ;;
  *) exit 2 ;;
esac
