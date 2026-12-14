#!/bin/bash
# Canonical login-node Python: execute inside the pinned kvrouter container.

set -euo pipefail

PROJECT_DIR=${PROJECT_DIR:-/scratch/$USER/projects/kv_baselines}
RUNNER="$PROJECT_DIR/infra/hpc/run.sh"

[[ -x "$RUNNER" ]] || { echo "Missing container runner: $RUNNER" >&2; exit 2; }
exec "$RUNNER" --no-nv python "$@"
