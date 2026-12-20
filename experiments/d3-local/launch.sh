#!/bin/bash
set -eu
cd "$(dirname "$0")"
exec 9>launcher.lock
flock -n 9 || exit 2
test ! -e STOP
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
echo $$ > runner.pid
sha256sum --quiet -c SHA256SUMS
if test -f checkpoint.sha256; then sha256sum --quiet -c checkpoint.sha256; fi
export END_TIME=$(($(date +%s)+18000))
echo "Scheduling until $(date -d @$END_TIME -Is)"
for attempt in 1 2 3; do
    echo "$(date -Is) attempt $attempt"
    if taskset -c 0-5 nice -n 10 /home/nicu/Sources/chilo/.venv/bin/python -u run.py; then
        find records labels -name '*.json' -print0 | sort -z | xargs -0 sha256sum > checkpoint.tmp
        sha256sum --quiet -c checkpoint.tmp
        mv checkpoint.tmp checkpoint.sha256
        echo "$(date -Is) verified checkpoint"
        exit 0
    fi
    if test -e STOP; then echo Paused; exit 0; fi
    if test "$attempt" -lt 3; then sleep 30; fi
done
echo "Failed after three attempts"
exit 1
