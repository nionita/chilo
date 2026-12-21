set -eu
cd "$(dirname "$0")"
sha256sum --quiet -c inputs.sha256
export OPENBLAS_NUM_THREADS=1
/home/nicu/Sources/chilo/.venv/bin/python -u score.py
sha256sum direct/*.json extended/*.json refs/*.json > results.sha256
sha256sum --quiet -c results.sha256
echo verified
