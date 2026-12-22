#!/bin/bash
set -eu
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec /home/nicu/Sources/chilo/.venv/bin/python -Bu deep_complete.py "$@"
