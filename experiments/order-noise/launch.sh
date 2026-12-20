#!/bin/bash
set -eu
cd "$(dirname "$0")"
exec 9>launcher.lock
flock -n 9 || exit 2
test ! -e STOP
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
echo $$ > runner.pid
sha256sum --quiet -c SHA256SUMS
for attempt in 1 2 3; do
    echo "$(date -Is) attempt $attempt"
    if taskset -c 0-5 nice -n 10 /home/nicu/Sources/chilo/.venv/bin/python -u run.py; then
        sha256sum records/*.json cache/*.json > results.sha256
        sha256sum --quiet -c results.sha256
        echo "$(date -Is) verified completion"
        exit 0
    fi
    if test -e STOP; then echo Paused; exit 0; fi
    if test "$attempt" -lt 3; then sleep 30; fi
done
echo "Failed after three attempts"
exit 1
