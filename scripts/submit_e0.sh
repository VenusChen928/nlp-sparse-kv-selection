#!/usr/bin/env bash
set -euo pipefail
study=$(cd "$(dirname "$0")/.." && pwd)
task=${1:?task}; id=${2:?unique E0 run ID}
data=${3:?absolute RULER_50 root}; model=${4:?absolute checkpoint root}
output=${5:?absolute output directory}
export PROJECT_DIR="$study/src/native" MODEL_PATH="$model"
source "$PROJECT_DIR/infra/hpc/config.sh"
"$PROJECT_DIR/infra/hpc/python.sh" "$study/experiments/e0_replay/preflight.py" "$task" "$id" \
  --data "$data" --model "$model" --output "$output"
sbatch --parsable --account=torch_pr_637_tandon_advanced --partition=h200_tandon --gres=gpu:h200:1 \
  --nodes=1 --ntasks=1 --cpus-per-task=6 --mem=96G --time=02:00:00 --job-name="$id" \
  --chdir="$study" --output="$output/slurm.log" "$study/experiments/e0_replay/job.sh" "$study" "$output/config.json"
