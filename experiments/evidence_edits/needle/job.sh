#!/usr/bin/env bash
set -euo pipefail
root=$1
index=${SLURM_ARRAY_TASK_ID:?missing array index}
cfg=$(awk -F '\t' -v n="$index" '$1==n {print $3; found++} END {if(found!=1) exit 1}' "$2")
out=$(dirname "$cfg")
export PROJECT_DIR="$root/baselines" OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
unset XDG_RUNTIME_DIR
printf 'array_job_id\tarray_index\tslurm_job_id\n%s\t%s\t%s\n' "$SLURM_ARRAY_JOB_ID" "$index" "$SLURM_JOB_ID" > "$out/slurm.tsv"
exec "$PROJECT_DIR/infra/hpc/run.sh" python "$root/experiments/evidence_edits/needle/worker.py" "$cfg"
