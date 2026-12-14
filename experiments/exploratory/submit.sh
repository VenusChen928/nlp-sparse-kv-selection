#!/usr/bin/env bash
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cap=9
cutoff="2026-12-11 13:00:00"
case "$1" in
  x1) last=2 ;;
  x23) last=5 ;;
  x45) last=3; cap=4; cutoff="2026-12-11 08:00:00" ;;
  *) exit 2 ;;
esac
batch="$root/artifacts/posthoc-$1-20261211"
export PROJECT_DIR="$root/baselines"
py="$PROJECT_DIR/infra/hpc/python.sh"
case "$2" in
  prepare)
    exec "$py" "$root/experiments/exploratory/campaign.py" "$1" --input /scratch/yc7009/projects/kv_baselines/RULER/data/RULER_50 --output "$batch"
    ;;
  submit)
    test "$(wc -l < "$batch/tasks.tsv")" -eq "$((last+1))"
    test "$(date +%s)" -lt "$(TZ=America/New_York date -d "$cutoff" +%s)"
    mkdir "$batch/dispatch-claim"
    receipt=$(sbatch --parsable --account="${SLURM_ACCOUNT:?set SLURM_ACCOUNT}" --partition=h100_tandon \
      --gres=gpu:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=128G --time=02:00:00 \
      --array="0-$last%$cap" --chdir="$root" --job-name="kv-$1" \
      --output="$batch/slurm_log/%A_%a.out" --error="$batch/slurm_log/%A_%a.err" \
      "$root/experiments/exploratory/job.sh" "$root" "$batch/tasks.tsv")
    job=${receipt%%;*}
    [[ "$job" =~ ^[0-9]+$ ]]
    printf '%s\n' "$job" | tee "$batch/slurm_job_id"
    exec "$py" "$root/experiments/matched_replay/check_preview.py" "$batch/tasks.tsv" --submitted "$job"
    ;;
  *) exit 2 ;;
esac
