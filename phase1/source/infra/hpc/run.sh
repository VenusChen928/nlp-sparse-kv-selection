#!/bin/bash
# Run one command in the repository's pinned Singularity/Conda environment.

set -euo pipefail
PROJECT_DIR=${PROJECT_DIR:-/scratch/$USER/projects/kv_baselines}
source "$PROJECT_DIR/infra/hpc/config.sh"

nv=1
if [[ "${1:-}" == "--no-nv" ]]; then
  nv=0
  shift
fi
if (( $# == 0 )); then
  echo "usage: infra/hpc/run.sh [--no-nv] command [args ...]" >&2
  exit 2
fi

singularity_args=(exec --bind "/scratch/$USER" --overlay "${OVERLAY_PATH}:ro")
if (( nv )); then singularity_args+=(--nv); fi

exec singularity "${singularity_args[@]}" "$SIF_PATH" /bin/bash -c '
  set -euo pipefail
  source "$CONDA_ENV_SH"
  conda activate "$ENV_NAME"
  # The historical /ext3/env.sh exports a malformed PYTHONPATH containing the
  # host PATH. The conda environment is complete, so remove that contamination.
  unset PYTHONPATH
  cd "$PROJECT_DIR"
  exec "$@"
' kv-baselines-env "$@"
