"""Stage the 240k cloud SPRT using the previous immutable Step5 opponent."""
from pathlib import Path
import hashlib,json,random,secrets,shutil,subprocess,sys
import chess

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

here=Path(__file__).resolve().parent
repo=here.parents[2]
build,old,out=map(Path,sys.argv[1:4])
test='--test' in sys.argv
assert digest(old/'SHA256SUMS')=='eddd8188b0c851e29e9ec3e36d8b23040e7425bf57228afb11cc3c04e3960437'
subprocess.run(['sha256sum','-c','--quiet','SHA256SUMS'],cwd=old,check=True)
assert digest(build/'d0')==digest(old/'step5')
previous=json.loads((old/'manifest.json').read_text())
seed=int(sys.argv[4]) if len(sys.argv)>4 and sys.argv[4]!='--test' else secrets.randbelow(2000000000)+1
pairs=4 if test else 5000
book=Path.home()/'Tune/open-moves/open-moves-unique.fen'
assert digest(book)==previous['book_source']
excluded=set((old/'openings.epd').read_text().splitlines())
pool={}
for line in book.read_text().splitlines():
    b=chess.Board(line)
    if b.is_valid() and not b.is_game_over():
        epd=b.epd()
        if epd not in excluded:
            pool.setdefault(epd,None)
openings=random.Random(seed).sample(list(pool),pairs)
flags=previous['flags']['5']
cfg={k:previous[k] for k in ('source','patch','values','build','book_source','each','threads_per_engine','workers','adjudication')}
if test:cfg['each'][1]='nodes=500'
cfg.update(name=out.name,seed=seed,pairs=pairs,arms=[['d300','d0']],
           flags={'d0':flags,'d300':flags.replace('250,300,0,376','250,300,300,376')},
           sprt=dict(model='normalized',elo0=0,elo1=5,alpha=.05,beta=.05),
           runner=subprocess.check_output(['git','rev-parse','HEAD'],cwd=here,text=True).strip(),
           reuse={dst:[name,digest(old/name)] for dst,name in [('d0','step5'),('net.bin','net.bin'),('fastchess','fastchess')]},
           profile='g4-1450-900-12, exclude previous cloud four-series openings',
           qualification=digest(build/'qualification.json'))
out.mkdir()
for path in [build/'stats',build/'d300',here/'match.py',here/'run.sh',here/'README.md',
             here.parent/'four/series.py',repo/'third_party/fastchess.LICENSE',repo/'third_party/json.LICENSE']:
    shutil.copy2(path,out/path.name)
(out/'manifest.json').write_text(json.dumps(cfg,indent=2,sort_keys=True)+'\n')
(out/'openings.epd').write_text('\n'.join(openings)+'\n')
(out/'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in sorted(out.iterdir())))
print(seed,digest(out/'SHA256SUMS'))
