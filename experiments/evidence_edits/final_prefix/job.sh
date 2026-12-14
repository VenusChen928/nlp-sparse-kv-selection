#!/usr/bin/env bash
set -euo pipefail
study=$1
index=${SLURM_ARRAY_TASK_ID:?expected a registered correction array element}
config=$(awk -F '\t' -v i="$index" '$1==i {print $3; n++} END {if(n!=1) exit 1}' "$2")
out=$(dirname "$config")
export PROJECT_DIR="$study/baselines" OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
unset XDG_RUNTIME_DIR
printf 'array_job_id\tarray_index\tslurm_job_id\n%s\t%s\t%s\n' "$SLURM_ARRAY_JOB_ID" "$index" "$SLURM_JOB_ID" > "$out/slurm.tsv"
exec "$PROJECT_DIR/infra/hpc/run.sh" python "$study/experiments/evidence_edits/final_prefix/worker.py" "$config"
