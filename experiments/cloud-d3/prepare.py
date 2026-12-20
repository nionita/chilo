"""Run inside staging with original verified inputs copied in for qualification."""
from run import digest, probe, Path, json, os
import sys
old=Path('../chilo-d2-depth-20261220').resolve()
local=Path('../../futility-d3-20261220').resolve()
here=Path.cwd()
prev=json.load(open(old/'manifest.json'))
inputs={k:prev['files'][k] for k in ('roots.json','weights.bin')}
assert all(digest(k)==v for k,v in inputs.items())
roots=json.load(open('roots.json'))
lanes=['off',0,174,750]
checks=[]
for i in [next(i for i,r in enumerate(roots) if r['phase']==phase) for phase in ('opening','middlegame','endgame')]:
    for lane in lanes:
        os.chdir(local)
        expected=probe(roots[i],lane,64,30000)
        os.chdir(here)
        assert expected==probe(roots[i],lane,64,30000)
        checks.append(dict(index=i,lane=lane,expected=expected))
assert all(sum(c['expected']['cuts'][2] for c in checks if c['lane']==k)>0 for k in lanes[1:])
manifest={k:prev[k] for k in ('engine_source','objects','flags','link','net','hash_mib','workers')}
manifest.update(name=here.name,source=sys.argv[1],inputs=inputs,checks=checks,
                probe_source=digest(local/'probe.cpp'),original_probe=digest(local/'probe'),
                files={k:digest(k) for k in ('probe','run.sh','run.py','README.md')},
                purpose='D3 incremental fixed nodes without depth 10 ceiling',d1=250,d2=300,
                lanes=lanes,budgets=[200000,500000,1000000],command='./run.sh full')
Path('manifest.json').write_text(json.dumps(manifest,indent=2))
