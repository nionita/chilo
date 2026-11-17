#!/usr/bin/env python3
"""Prepare, never launch, the committed three-parameter cloud NMP BO run."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

import run_nmp_depth_pilot as common

REPO=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--corpus',type=Path,required=True)
    p.add_argument('--tinibo',type=Path,default=REPO.parent/'tinibo')
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--name',default='nmp-bo1-2k-d12-linux')
    p.add_argument('--cloud-python',default='/home/ubuntu/selfplay-bo-d5-150p-cloud01-linux/.venv/bin/python')
    p.add_argument('--cloud-weights',default='/home/ubuntu/nmp-gate-pilot1-linux/weights/g4t4.bin')
    p.add_argument('--bo-points',type=int,default=24)
    a=p.parse_args()
    for location in (REPO,a.tinibo):
        if subprocess.check_output(['git','status','--porcelain'],cwd=location).strip():
            p.error(f'committed clean source required: {location}')
    if not a.name.replace('-','').isalnum() or a.bo_points<0:p.error('invalid name or budget')
    stage=a.output_dir/a.name
    archive=a.output_dir/(a.name+'.tgz')
    if stage.exists() or archive.exists():p.error('fresh stage/archive required')
    manifest=json.loads((a.corpus/'manifest.json').read_text())
    if manifest['partitions']['development']['positions']!=2000:p.error('exactly 2000 development roots required')
    if common.sha(a.corpus/'development.fen')!=manifest['partitions']['development']['fen_sha256']:
        p.error('corpus hash mismatch')
    for folder in ('scripts','config','inputs','source/generated','lib/tinibo'):(stage/folder).mkdir(parents=True)
    sources=['attack.cpp','movegen.cpp','make_unmake.cpp','perft_lib.cpp','eval.cpp','search.cpp','syzygy.cpp','fathom.cpp','chilo.cpp',
             'engine.h','chess_position.h','chess_tables.h','search_pruning.h','search_nmp.h',
             'generated/generated_nnue_weights.h','search_lmr.h','third_party/picosha2.h',
             'third_party/fathom/tbprobe.h','third_party/fathom/tbprobe.c',
             'third_party/fathom/tbconfig.h','third_party/fathom/tbchess.c','third_party/fathom/stdendian.h',
             'third_party/fathom/LICENSE','third_party/fathom/CHILO.md']
    for name in sources:
        (stage/'source'/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(REPO/name,stage/'source'/name)
    for name in ('run_nmp_bo.py','run_nmp_depth_pilot.py','verify_nmp_bo_runtime.py'):
        shutil.copy2(REPO/'scripts'/name,stage/'scripts'/name)
    for path in (a.tinibo/'tinibo').glob('*.py'):shutil.copy2(path,stage/'lib/tinibo'/path.name)
    shutil.copy2(a.corpus/'development.fen',stage/'inputs/development.fen')
    shutil.copy2(a.corpus/'manifest.json',stage/'inputs/corpus_manifest.json')
    # Design generation is objective-free; no compiler, engine or optimizer is launched.
    sys.path.insert(0,str(a.tinibo))
    import run_nmp_bo as bo
    bounds=[[-400,400],[5,30],[2,4]]
    config={'schema':bo.SCHEMA,'source_dir':'../source','weights':a.cloud_weights,
            'input':'../inputs/development.fen','positions':2000,'depth':12,
            'node_cap':1000000000,'timeout_s':3600,'bounds':bounds,'seed':2026102902,
            'bootstrap':bo.design(2026102902,bounds),'bo_points':a.bo_points,'compiler':'g++','model':bo.MODEL}
    (stage/'config/bo.json').write_text(json.dumps(config,indent=2)+'\n')
    net=Path('/home/nicu/Tune/nmp/artifacts/chilo-g4t4-64x8.bin')
    (stage/'external.sha256').write_text(f'{common.sha(net)}  {a.cloud_weights}\n')
    (stage/'environment.sh').write_text(f'''#!/bin/bash
python={a.cloud_python!r}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$root/lib"
test -x "$python" || {{ echo "Missing existing Python runtime: $python" >&2; exit 1; }}
''')
    (stage/'verify.sh').write_text('''#!/bin/bash
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$root"
. ./environment.sh
sha256sum -c package-files.sha256
sha256sum -c external.sha256
command -v g++ >/dev/null || { echo 'g++ required; no automatic apt/sudo install' >&2; exit 1; }
"$python" scripts/run_nmp_bo.py --config config/bo.json --run-dir run --dry-run
"$python" scripts/verify_nmp_bo_runtime.py --config config/bo.json
''')
    (stage/'run.sh').write_text('''#!/bin/bash
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$root"
. ./environment.sh
sha256sum -c package-files.sha256 >/dev/null
sha256sum -c external.sha256 >/dev/null
exec "$python" scripts/run_nmp_bo.py --config config/bo.json --run-dir run --resume "$@"
''')
    (stage/'collect.sh').write_text(f'''#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
test -f run/results.json
archive=/tmp/{a.name}-results.tgz
test ! -e "$archive" || {{ echo 'Result archive already exists; choose a fresh name' >&2; exit 1; }}
tar -czf "$archive" config inputs/corpus_manifest.json package_manifest.json package-files.sha256 runner.log run/manifest.json run/limits.json run/state.json run/status.json run/results.json
sha256sum "$archive"
''')
    (stage/'README.md').write_text(f'''# NMP BO: 2,000 roots, depth 12

24 fixed space-filling bootstrap points (8 per reduction base), then {a.bo_points}
BO-guided attempts. Three integer parameters: gate offset [-400,400], gate depth
multiplier [5,30], reduction base {{2,3,4}}. Formula and fixed settings match the
NMP pilot: min beta -2000; depth divisor 4; eval divisor 512; c07 futility;
linear RFP 100/6; g4t4. No old 100-root pilot labels are imported into this
different 2k objective. Held-out roots stay local and are not searched.

Source is included so each tuple is compiled once, sequentially, with g++.
Completed binaries are hashed and reused. No apt/sudo/pip install is performed.
The existing cloud NumPy environment and g4t4 are reused by explicit path/hash;
tinibo is included from its committed source. If verification reports a missing
runtime/compiler, stop and report that; do not silently switch environments.

Copy the incoming archive to /tmp, extract into a NEW permanent folder:

    tar -xzf /tmp/{a.name}.tgz -C /home/ubuntu
    cd /home/ubuntu/{a.name}
    ./verify.sh
    nohup ./run.sh > runner.log 2>&1 < /dev/null & echo $! > run.pid

Verification launches no engine. One compiler/search/model fit at a time;
BLAS/OpenMP threads are limited to one. No cloud match is launched implicitly.
The objective is log(total iterative-deepening nodes), NOT sum(log(nodes)).
BO uses scaled-input ARD Matern-5/2, learned residual noise plus zero measurement
variance, LCB kappa 0.5 and length-scale bounds [0.05,10]. It considers the full
62,478-tuple grid and excludes attempted points. Duplicate exact measurements
cannot improve this deterministic objective. Every completed proposal retains
mean/std/acquisition and fit diagnostics. Bootstrap corners/interior coverage
are explicit before fitting any proposal, not a 20/80 local/global mixture.

Progress is printed every 100 roots. See runner.log and run/status.json.
Graceful persistent stop: touch run/STOP (after run exists). It finishes the
current position. To restart, remove only run/STOP and run the same nohup command.
Disconnect/crash: rerun the same command; an unfinished root is repeated, all
fsynced completed roots are reused. Pending tuple and optimizer RNG state were
reserved before launch; results and tell/checkpoint commit together. A lock
prevents concurrent writers; a leftover lock FILE does not block restart.
On Linux, the search/compiler child is killed if the supervisor dies. SIGTERM
requests a boundary stop; use STOP if you want cron to keep it stopped.

Optional cron retry (manually install only if wanted; no automatic cron edits):

    */10 * * * * /home/ubuntu/{a.name}/run.sh >> /home/ubuntu/{a.name}/runner.log 2>&1

The lock rejects overlaps and STOP is respected. Comment out cron when done.
Do not change frozen config/source/net/inputs/runtime during a run. A changed
fingerprint fails rather than silently mixing measurements or restoring a
different numerical model. Future proposal reconfiguration needs an explicit
fresh refit/import procedure; compatible measured data are not thereby invalid.

After a stop/completion, the budget can be increased without a new experiment:

    ./run.sh --extend-bo-points 48

This raises the TOTAL BO-guided budget to 48 (24 bootstrap + 48 BO), records the
change and starts no search. It preserves a pending tuple. Remove STOP and
relaunch normally when ready. This is different from editing the frozen config.

Safety caps: 1B nodes / 3,600 seconds per root. A genuinely incomplete search
invalidates the WHOLE tuple: no partial objective, no penalty fed to the GP,
and the remaining roots are not searched. It consumes one attempt; diagnostics
remain available. Any invalid bootstrap point blocks entry into BO until its
resource/evaluation issue is understood; invalid BO points consume an attempt
and later proposals continue. Shutdown-interrupted searches
are not recorded as invalid parameter points. Inspect invalid counts before
accepting the result as a completed 48-point optimization.

When finished, return LIGHT summaries/state first:

    ./collect.sh

It writes /tmp/{a.name}-results.tgz and its SHA-256. No full journals, binaries,
source trees or large stores are transferred back for initial ranking. Keep
run/measurements (position journals), run/builds and this package on the cloud
for recovery/evidence until retention is explicitly decided. Complete evidence
backup/machine migration is a separate operation; this summary export is not one.
Timed SPRT and held-out/deeper checks remain separate from this node objective.
''')
    for name in ('environment.sh','verify.sh','run.sh','collect.sh'):(stage/name).chmod(0o755)
    receipt={'schema':'chilo.nmp_bo_package.v1',
             'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
             'tinibo_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=a.tinibo,text=True).strip(),
             'config':config,'external_weights_sha256':common.sha(net),'cloud_python':a.cloud_python,
             'files':{str(f.relative_to(stage)):common.sha(f) for f in stage.rglob('*') if f.is_file()}}
    (stage/'package_manifest.json').write_text(json.dumps(receipt,indent=2)+'\n')
    (stage/'package-files.sha256').write_text(''.join(f'{common.sha(f)}  {f.relative_to(stage)}\n'
        for f in sorted(stage.rglob('*')) if f.is_file()))
    with tarfile.open(archive,'w:gz') as t:t.add(stage,arcname=a.name)
    print(archive,archive.stat().st_size,common.sha(archive))


if __name__=='__main__':main()
