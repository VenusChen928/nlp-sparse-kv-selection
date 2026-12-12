#!/usr/bin/env bash
# Run paper targets with the project's CPU container and optional private render dependencies.
set -euo pipefail
paper=$(cd "$(dirname "$0")" && pwd)
export PAPER_DIR="$paper" PROJECT_DIR="$(cd "$paper/../src/native" && pwd)"
exec "$PROJECT_DIR/infra/hpc/run.sh" --no-nv bash -c '
  set -eu
  cd "$PAPER_DIR"
  deps="$PAPER_DIR/../artifacts/paper"
  export PYTHONPATH="$deps/site:$PAPER_DIR/../src" MPLCONFIGDIR="$deps/mpl"
  export PATH="$deps/poppler/usr/bin:$PATH" LD_LIBRARY_PATH="$deps/poppler/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
  if test -d "$deps/texlive/usr/share/texlive/texmf-dist"; then
    export PAPER_LUA_TREE="$deps/texlive/usr/share/texlive/texmf-dist" TEXMFCACHE="$deps/tex-cache"
  fi
  export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
  exec "$@"
' paper "$@"
