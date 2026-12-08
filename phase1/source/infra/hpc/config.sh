#!/bin/bash
# Repository-wide HPC defaults. Source this file on the host; source
# CONDA_ENV_SH only after entering the Singularity overlay.

PROJECT_DIR=${PROJECT_DIR:-/scratch/$USER/projects/kv_baselines}
MODEL_PATH=${MODEL_PATH:-/scratch/$USER/models/Qwen3-4B-Instruct-2507}
REQUIRE_MODEL_PATH=${REQUIRE_MODEL_PATH:-1}
ENV_NAME=${ENV_NAME:-kvrouter}
CONDA_ENV_SH=${CONDA_ENV_SH:-/ext3/env.sh}
SINGULARITY_DIR=${SINGULARITY_DIR:-/scratch/$USER/kv_baselines_env}
OVERLAY_PATH=${OVERLAY_PATH:-$(find "$SINGULARITY_DIR" -maxdepth 1 -name 'overlay-*.ext3' | head -n 1)}
SIF_PATH=${SIF_PATH:-$(find "$SINGULARITY_DIR" -maxdepth 1 -name '*.sif' | head -n 1)}

if [[ "$REQUIRE_MODEL_PATH" != "0" && "$REQUIRE_MODEL_PATH" != "1" ]]; then
  echo "REQUIRE_MODEL_PATH must be 0 or 1, got $REQUIRE_MODEL_PATH" >&2
  return 2
fi
if [[ ! -d "$PROJECT_DIR" ]]; then
  echo "missing PROJECT_DIR: $PROJECT_DIR" >&2
  return 2
fi
if [[ "$REQUIRE_MODEL_PATH" == "1" && ! -d "$MODEL_PATH" ]]; then
  echo "missing MODEL_PATH: $MODEL_PATH" >&2
  return 2
fi
if [[ -z "$OVERLAY_PATH" || ! -f "$OVERLAY_PATH" || -z "$SIF_PATH" || ! -f "$SIF_PATH" ]]; then
  echo "missing Singularity overlay or SIF under $SINGULARITY_DIR" >&2
  return 2
fi

export PROJECT_DIR MODEL_PATH REQUIRE_MODEL_PATH ENV_NAME CONDA_ENV_SH OVERLAY_PATH SIF_PATH
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_CACHE=${HF_HUB_CACHE:-$HF_HOME/hub}
export HF_DATASETS_CACHE=${HF_DATASETS_CACHE:-$HF_HOME/datasets}
export PYTORCH_CUDA_ALLOC_CONF=${PYTORCH_CUDA_ALLOC_CONF:-expandable_segments:True}
export PYTHONUNBUFFERED=1
export PYTHONDONTWRITEBYTECODE=1
