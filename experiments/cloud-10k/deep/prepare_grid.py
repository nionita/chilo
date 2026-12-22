"""Generate the five missing 1.28M lanes using the pinned depth extension."""
import hashlib
import json
from pathlib import Path
import runpy
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


parent = Path('../chilo-fp-deep-20261221')
contract = '710caed7d656f8002137bc92aa14ff8440297fe02ccfb36af839459ea0698025'
if sha(parent/'manifest.json') != contract:
    raise ValueError('unexpected deep contract')
cfg = json.loads((parent/'manifest.json').read_bytes())
for name in ['run.sh','run.py']:
    if sha(parent/name) != cfg['files'][name]:
        raise ValueError(name)
    Path(name).write_bytes((parent/name).read_bytes())
Path('run.sh').chmod(0o755)
code = Path('run.py').read_text()
old = "['../chilo-fp-10k-20261221']"
if code.count(old) != 1:
    raise ValueError('input source')
Path('run.py').write_text(code.replace(old,"['../chilo-fp-deep-20261221','../chilo-fp-10k-20261221']"))
Path('README.md').write_bytes(Path(__file__).with_name('grid.md').read_bytes())
for name,digest in cfg['inputs'].items():
    source = Path('../chilo-fp-10k-20261221')/name
    if sha(source)!=digest:
        raise ValueError(name)
    Path(name).write_bytes(source.read_bytes())
Path('probe').chmod(0o755)
roots = json.loads(Path('roots.json').read_bytes())
probe = runpy.run_path('run.py')['probe']
lanes = [50,100,300,450,600]
cfg.update(name=Path.cwd().name,source=sys.argv[1],paired_contract=contract,
           lanes=lanes,files={n:sha(n) for n in ('run.py','run.sh','README.md')},
           checks=[dict(index=i,lane=m,expected=probe(roots[i],m,64,30000))
                   for i,m in enumerate(lanes)])
Path('manifest.json').write_text(json.dumps(cfg,indent=2)+'\n')
Path('SHA256SUMS').write_text(sha('manifest.json')+'  manifest.json\n')
