#!/bin/bash
set -eu
cd "$(dirname "$0")"
test ! -e STOP
exec 9>launcher.lock
flock -n 9
export OPENBLAS_NUM_THREADS=1
echo $$ > runner.pid
taskset -c 4,5 nice -n 13 /home/nicu/Sources/chilo/.venv/bin/python -u run.py
sha256sum records/*.json > results.sha256
echo "Analysis complete $(date -Is)"
