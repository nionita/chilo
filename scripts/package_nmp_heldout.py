#!/usr/bin/env python3
"""Package a serial held-out check using exact existing cloud BO artifacts."""
import argparse
import ast
import json
from pathlib import Path
import shutil
import subprocess
import tarfile

import run_nmp_depth_pilot as pilot

REPO=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,required=True,help='accepted compact BO export directory')
    p.add_argument('--corpus',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--name',default='nmp-bo1-heldout-d12-linux')
    p.add_argument('--cloud-bo-root',default='/home/ubuntu/nmp-bo1-2k-d12-linux')
    p.add_argument('--cloud-pilot-root',default='/home/ubuntu/nmp-gate-pilot1-linux')
    a=p.parse_args()
    if subprocess.check_output(['git','status','--porcelain'],cwd=REPO).strip():p.error('committed clean source required')
    if not a.name.replace('-','').isalnum():p.error('invalid package name')
    master=json.loads((a.results/'run/manifest.json').read_text())
    results=json.loads((a.results/'run/results.json').read_text())
    identity=master['identity']
    if master['contract_sha256']!=pilot.digest(identity):p.error('invalid BO identity')
    if identity['scripts']['run_nmp_bo.py']!=pilot.sha(REPO/'scripts/run_nmp_bo.py'):
        p.error('BO artifact-key implementation changed; do not guess build paths')
    sample=json.loads((a.corpus/'manifest.json').read_text())
    heldout=a.corpus/'heldout.fen'
    if pilot.sha(heldout)!=sample['partitions']['heldout']['fen_sha256'] or sample['partitions']['heldout']['positions']!=2000:
        p.error('unexpected held-out corpus')
    if pilot.sha(a.corpus/'development.fen')!=identity['inputs']['input']:p.error('corpus partitions belong to another BO run')
    boot=min((m for m in results['measurements'] if m['phase']=='bootstrap' and m['valid']),key=lambda m:m['nodes'])
    best=results['best']
    if not best['valid'] or best==boot:p.error('expected two distinct selected measurements')
    fixed=None
    for node in ast.parse((REPO/'scripts/run_nmp_bo.py').read_text()).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='FIXED' for t in node.targets):
            fixed=ast.literal_eval(node.value)
    if fixed is None:p.error('missing compile contract')
    source_id=pilot.digest({'source':identity['source'],'compiler':identity['compiler']})
    candidates=[];external={};selection=[]
    for alias,m in (('bo-winner',best),('bootstrap-best',boot)):
        key=pilot.digest({'source':source_id,'params':m['params'],'fixed':fixed})
        engine=f'{a.cloud_bo_root}/run/builds/{key}/chilo'
        external[engine]=m['engine_sha256']
        candidates.append({'id':alias,'engine':engine,'params':m['params'],'development_nodes':m['nodes']})
        selection.append({'alias':alias,'index':m['index'],'params':m['params'],'engine_sha256':m['engine_sha256'],'build_key':key})
    control=json.loads(Path('/home/nicu/Tune/nmp/artifacts/control.json').read_text())
    engine=f'{a.cloud_pilot_root}/tools/control'
    candidates.append({'id':'control','engine':engine,'nmp':'legacy'})
    external[engine]=control['engine_sha256']
    weights=f'{a.cloud_pilot_root}/weights/g4t4.bin'
    external[weights]=identity['inputs']['weights']
    stage=a.output_dir/a.name;archive=a.output_dir/(a.name+'.tgz')
    if stage.exists() or archive.exists():p.error('fresh stage/archive required')
    for d in ('scripts','config','inputs'):(stage/d).mkdir(parents=True)
    shutil.copy2(REPO/'scripts/run_nmp_depth_pilot.py',stage/'scripts/run_nmp_depth_pilot.py')
    shutil.copy2(heldout,stage/'inputs/heldout.fen')
    shutil.copy2(a.corpus/'manifest.json',stage/'inputs/corpus_manifest.json')
    config={'schema':'chilo.nmp_depth_pilot.v1','input':'../inputs/heldout.fen','weights':weights,
            'depths':[12],'node_cap':identity['config']['node_cap'],
            'timeout_s':identity['config']['timeout_s'],'candidates':candidates}
    (stage/'config/eval.json').write_text(json.dumps(config,indent=2)+'\n')
    (stage/'external.sha256').write_text(''.join(f'{h}  {path}\n' for path,h in external.items()))
    (stage/'verify.sh').write_text('''#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
sha256sum -c package-files.sha256
sha256sum -c external.sha256
python3 scripts/run_nmp_depth_pilot.py --config config/eval.json --run-dir run --dry-run
''')
    (stage/'run.sh').write_text('''#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
sha256sum -c package-files.sha256 >/dev/null
sha256sum -c external.sha256 >/dev/null
exec python3 scripts/run_nmp_depth_pilot.py --config config/eval.json --run-dir run --resume
''')
    (stage/'collect.sh').write_text(f'''#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
test -f run/results.json
archive=/tmp/{a.name}-results.tgz
test ! -e "$archive" || {{ echo 'Archive exists; choose a fresh name' >&2; exit 1; }}
tar -czf "$archive" config inputs/corpus_manifest.json package_manifest.json package-files.sha256 external.sha256 runner.log run/manifest.json run/status.json run/results.json run/records.jsonl
sha256sum "$archive"
''')
    (stage/'README.md').write_text(f'''# NMP BO 1 held-out check

One worker, 2,000 untouched held-out roots, depth 12: winner [-51,5,4],
best bootstrap [-100,21,4], and frozen legacy control. All share c07 futility,
linear RFP 100/6 and g4t4. This is a node-efficiency check, not a strength test.
No recompile or BO fit: the two EXACT measured cloud binaries are reused by
their recorded build-key paths and verified SHA-256. The existing pilot control
and g4t4 are also reused. Keep both earlier cloud package/run directories.

Only missing held-out FENs, metadata/config, committed runner and launchers are
included. Standard-library python3 suffices; no venv/NumPy/tinibo/apt/pip needed.

Copy archive into /tmp, then run separately:

    tar -xzf /tmp/{a.name}.tgz -C /home/ubuntu
    cd /home/ubuntu/{a.name}
    ./verify.sh
    nohup ./run.sh > runner.log 2>&1 < /dev/null & echo $! > run.pid

Verification launches no search. If a dependency is missing/hash-mismatched,
stop and report it; do not substitute or rebuild a measured executable.
Approximate runtime: 2–3 hours. See runner.log and run/status.json.
The launcher resumes completed per-root journal records after interruption.
A leftover lock file does not block restart; a live writer does. Graceful stop:
touch run/STOP after run exists. Remove only run/STOP before resuming with the
same nohup command. Child searches die if their supervisor dies. SIGTERM asks
for a boundary stop; shutdown-interrupted failed roots are not committed.

Caps match BO: 1B nodes and 3,600 seconds/root. Any incomplete root invalidates
the entire candidate/depth cell and remaining roots of that cell are skipped.
Never compare partial totals. Other candidates continue for diagnostics.

When complete, ./collect.sh writes /tmp/{a.name}-results.tgz and SHA-256.
Per-root rows are included here because we need paired held-out comparisons
and outlier diagnostics; 6,000 records are small. No full BO history, binaries,
source tree or old journals are transferred. Keep cloud originals until the
returned data are accepted. No SPRT, promotion or further BO starts implicitly.
''')
    for name in ('verify.sh','run.sh','collect.sh'):(stage/name).chmod(0o755)
    receipt={'schema':'chilo.nmp_heldout_package.v1',
             'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
             'bo_contract_sha256':master['contract_sha256'],'selection':selection,'config':config,
             'external_artifacts':external,'control_receipt':control,
             'heldout_sha256':pilot.sha(heldout),'workers':1,
             'files':{str(f.relative_to(stage)):pilot.sha(f) for f in stage.rglob('*') if f.is_file()}}
    (stage/'package_manifest.json').write_text(json.dumps(receipt,indent=2)+'\n')
    (stage/'package-files.sha256').write_text(''.join(f'{pilot.sha(f)}  {f.relative_to(stage)}\n'
        for f in sorted(stage.rglob('*')) if f.is_file()))
    with tarfile.open(archive,'w:gz') as t:t.add(stage,arcname=a.name)
    print(archive,archive.stat().st_size,pilot.sha(archive))


if __name__=='__main__':main()
