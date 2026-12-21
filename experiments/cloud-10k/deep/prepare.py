"""Generate a small depth extension from the frozen 10k cloud package."""
import hashlib
import json
from pathlib import Path
import sys

parent = Path('../chilo-fp-10k-20261221')
contract = 'c476565453645d126b847285a73ad3b857006f8361a7834c63da312ca3d7171d'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if sha(parent/'manifest.json') != contract:
    raise ValueError('unexpected parent manifest')
cfg = json.loads((parent/'manifest.json').read_bytes())
for name, digest in {**cfg['files'], **cfg['inputs']}.items():
    if sha(parent/name) != digest:
        raise ValueError(name)
for name in ['roots.json','probe']:
    cfg['inputs'][name] = cfg['files'][name]
code = (parent/'run.py').read_text()
code = code.replace("['../chilo-d3-nodes-20261220','../chilo-d2-depth-20261220']",
                    "['../chilo-fp-10k-20261221']")
code = code.replace('local.write_bytes(source.read_bytes())',
                    'local.write_bytes(source.read_bytes())\n            if name=="probe": local.chmod(0o755)')
code = code.replace("len(record['results'])==12",
                    "[(z['lane'],z['budget']) for z in record['results']]==[(m,1280000) for m in config['lanes']]")
code = code[:code.index('            for short in results')] + code[code.index('        record = dict(results='):]
Path('run.py').write_text(code)
Path('run.sh').write_bytes((parent/'run.sh').read_bytes())
Path('run.sh').chmod(0o755)
Path('README.md').write_bytes(Path(__file__).with_name('README.md').read_bytes())
cfg.update(name=Path.cwd().name,source=sys.argv[1],parent_contract=contract,
           parent_source=cfg['source'],budgets=[1280000],
           completed_grid=[400000,500000,640000,800000,1000000,1280000],
           files={n:sha(n) for n in ('run.py','run.sh','README.md')})
Path('manifest.json').write_text(json.dumps(cfg,indent=2)+'\n')
Path('SHA256SUMS').write_text(sha('manifest.json')+'  manifest.json\n')
