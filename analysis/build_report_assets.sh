#!/usr/bin/env bash
# Build the CPU publication assets from retained inputs.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
runs=$(realpath "${1:?supply the run artifact root}")
out=$(realpath -m "${2:?supply the report output root}")
export PROJECT_DIR="$root/src/native" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$PROJECT_DIR/infra/hpc/python.sh" "$root/analysis/build_report_assets.py" --runs "$runs" --output "$out" --defer-paper-bindings
module load r/4.5.1
mkdir -p "$runs/report-cpu-audit/rtmp"
export SLURM_TMPDIR="$runs/report-cpu-audit/rtmp" LC_ALL=C.UTF-8
Rscript "$root/analysis/render_report_assets.R" "$out"
"$PROJECT_DIR/infra/hpc/python.sh" "$root/analysis/paper_ledger.py" --report "$out"
