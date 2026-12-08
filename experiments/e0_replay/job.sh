#!/usr/bin/env bash
set -euo pipefail
study=$1
export PROJECT_DIR="$study/src/native" OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
exec "$PROJECT_DIR/infra/hpc/run.sh" python "$study/experiments/e0_replay/run.py" "$2"
