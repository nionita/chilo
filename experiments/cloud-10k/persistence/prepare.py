"""Freeze the tested probe, inherited inputs and cloud preflight."""
from run import *
import shutil
import sys

here=Path(__file__).resolve().parent
b,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
old=out.parent/'chilo-fp-deep-grid-20261222'
source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=here,text=True).strip()
require(not subprocess.check_output(['git','status','--porcelain','--','.'],cwd=here),'commit first')
require(sha((old/'manifest.json').read_bytes())=='e2c38f1961b34b0c4b74c9ac2a560148c986ff43eb2c8b21f1af8939f5926060','parent')
parent=json.loads((old/'manifest.json').read_bytes())
inputs={name:parent['inputs'][name] for name in ('weights.bin','roots.json')}
for name,h in inputs.items():
    require(sha((b/name).read_bytes())==h,name)
os.chdir(b)
root=json.loads(Path('roots.json').read_bytes())[0]
checks={}
for k in LANES:
    x=probe(root,k,30000)
    validate(x,k,30000)
    checks[k]=sha(encode(x))
paths=[here/n for n in ('run.py','run.sh','README.md')]+[b/'probe']
cfg=dict(name=out.name,source=source,lanes=LANES,caps=CAPS,checks=checks,inputs=inputs,
         files={p.name:sha(p.read_bytes()) for p in paths},
         generator=sha((b/'instrumented.cpp').read_bytes()),
         compiler=subprocess.check_output(['g++','-dumpfullversion'],text=True).strip(),
         engine_source=parent['engine_source'],flags=parent['flags'],link=parent['link'],
         objects={k:v for k,v in parent['objects'].items() if k!='search.avx2.o'},
         hash_mib=24,net=parent['net'],workers=1,root_count=10000,depth_limit=64,
         requests=140000,partial=True,tablebases=False)
out.mkdir()
for p in paths:
    shutil.copy2(p,out/p.name)
(out/'manifest.json').write_text(json.dumps(cfg,sort_keys=True,indent=2)+'\n')
(out/'SHA256SUMS').write_text(''.join(f'{sha(p.read_bytes())}  {p.name}\n' for p in sorted(out.iterdir())))
print(out,sha((out/'manifest.json').read_bytes()))
