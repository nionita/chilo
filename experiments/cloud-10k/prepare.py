"""From the package directory, pass the committed experiment revision."""
import json
import sys
from pathlib import Path
from run import digest, probe

old = json.loads(Path('../chilo-d3-nodes-20261220/manifest.json').read_text())
cfg = {k:old[k] for k in ('engine_source','objects','flags','link','net','hash_mib','workers','lanes','d1','d2')}
cfg.update(name=Path.cwd().name,source=sys.argv[1],inputs={'weights.bin':old['inputs']['weights.bin']},
           files={n:digest(n) for n in ('probe','roots.json','run.py','run.sh','README.md')},
           probe_source=digest(Path(__file__).with_name('probe.cpp')),
           provenance=digest('../../fp-10k-stage-20261221/provenance.json'),
           budgets=[125000,200000,320000],completed_grid=[100000,125000,160000,200000,250000,320000],
           partial_root_result=True,seed=20261221,dev=6000,val=4000)
roots=json.loads(Path('roots.json').read_text())
cfg['checks']=[dict(index=i,lane=l,expected=probe(roots[i],l,64,30000)) for i,l in enumerate(cfg['lanes'])]
Path('manifest.json').write_text(json.dumps(cfg,indent=2)+'\n')
Path('SHA256SUMS').write_text(digest('manifest.json')+'  manifest.json\n')
