"""From a fresh staging directory containing run.py, probe and weights.bin."""
from pathlib import Path
import subprocess, json, random, sys
from run import digest, probe, encode

old = Path(sys.argv[1])
source = sys.argv[2]
obj = old.parent/'fp1-250-sprt-20261219'
inputs = {p.name:digest(p) for p in (old/k for k in ['receipt.json','probe','roots.json','validation.json','results.sha256'])}
assert digest('weights.bin')==json.loads((old/'receipt.json').read_text())['files']['weights.bin']
rng = random.Random(20261220)
pilot, rest = [], []
for split, file in [('development','roots.json'),('validation','validation.json')]:
    groups = {k:[] for k in ['opening','middlegame','endgame']}
    for i,r in enumerate(json.loads((old/file).read_text())['roots']):
        record=json.loads((old/split/f'{i:05}.json').read_text())
        assert record['id']==r['id'] and record['contract']==inputs['receipt.json']
        root={k:r[k] for k in ('id','phase','fen','start_fen','history')}
        root.update(split=split, index=i, lanes=[300,450]+([0] if '10' not in record['ref'] else []))
        groups[r['phase']].append(root)
    for group in groups.values():
        rng.shuffle(group)
        pilot.extend(group[:10])
        rest.extend(group[10:])
rng.shuffle(pilot)
rng.shuffle(rest)
roots=pilot+rest
assert len(roots)==len({r['id'] for r in roots})==3200 and sum(len(r['lanes']) for r in roots)==6462
Path('roots.json').write_bytes(encode(roots))
checks=[]
for index in (0,1,2):
    r=roots[index]
    for lane in (0,300,450):
        request='\n'.join([f'{2 if lane else 1} 6 100000000 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
        cmd=['./probe','weights.bin','250',str(lane or 51),'174','501','752','0','5','3']
        def output(cwd):
            return subprocess.check_output(cmd,cwd=cwd,text=True,input=request)
        assert output(old)==output('.')
        checks.append(dict(index=index,lane=lane,expected=probe(r,lane,6,100000000)))
manifest=dict(name=Path.cwd().name,source=source,engine_source=json.loads((obj/'receipt.json').read_text())['source'],
              objects={f.name:digest(f) for f in (obj/'obj1/release-avx2').glob('*.o')},
              flags=(obj/'flags1.txt').read_text().strip(),link='g++ -static -std=c++17 -O3 -DNDEBUG -DCHILO_AVX2 -mavx2',
              probe_source=digest(old/'probe.cpp'),net='g4-1450-900-12',seed=20261220,
              purpose='D1 250 alone (62 missing controls), plus ordinary D2 300 and 450, fixed depths 9 and 10',
              cap=100000000,workers=1,hash_mib=24,command='./run.sh pilot then ./run.sh full --resume',
              local_inputs=inputs,checks=checks,files={k:digest(k) for k in ['run.sh','run.py','weights.bin','probe','roots.json','README.md']})
Path('manifest.json').write_text(json.dumps(manifest,indent=2))
