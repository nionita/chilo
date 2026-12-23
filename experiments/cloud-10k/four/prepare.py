"""Generate two independent, paired, fixed-length series."""
from pathlib import Path
import hashlib,json,random,secrets,shutil,sys
import chess


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make(b,out,kind,seed):
    smoke=kind.startswith('test')
    cloud=kind.endswith('cloud')
    n=3 if smoke else 1350 if cloud else 1920
    source=Path.home()/'Tune/open-moves/open-moves-unique.fen'
    pool={}
    for line in source.read_text().splitlines():
        board=chess.Board(line)
        if board.is_valid() and not board.is_game_over():
            pool.setdefault(board.epd(),board.epd())
    book=random.Random(seed).sample(list(pool),n)
    out.mkdir()
    for name in ['fastchess','net.bin','step3','step4','step5','original','qualification.json']:
        shutil.copy2(b/name,out/name)
    shutil.copy2(Path(__file__).with_name('series.py'),out/'series.py')
    each=['proto=uci']+(['nodes=500' if smoke else 'nodes=240000'] if cloud else
          ['tc=0.3+0.003' if smoke else 'tc=40+0.4','timemargin=50'])
    each+=['restart=on','option.Hash=24','option.Rule50EvalDamping=false','option.QSFrontierChecks=true',
           'option.PartialRootResult=true','option.SyzygyProbeLimit=0']
    cfg=dict(name=out.name,kind=kind,source='538d147913cd2ff41d42fb630dfbdec3278a6b99',
        patch=digest(b.parent/'g4-1450-900-12/frozen/piece-values.patch'),values=[222,742,742,939,1433],
        flags={k:(b/('flags'+k)).read_text().strip() for k in '345O'},build='g++ -std=c++17 -O3 -DNDEBUG -DCHILO_AVX2 -mavx2',
        qualification='96 first grid roots, 240k cold nodes per engine',
        book_source=digest(source),seed=seed,pairs=n,workers=1 if cloud else 4,threads_per_engine=1,
        each=each,adjudication=False,arms=[['step4','step3'],['step5','step4'],['step5','original']])
    (out/'openings.epd').write_text('\n'.join(book)+'\n')
    (out/'manifest.json').write_text(json.dumps(cfg,indent=2)+'\n')
    (out/'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in sorted(out.iterdir())))


if __name__=='__main__':
    make(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]) if len(sys.argv)>4 else secrets.randbelow(2000000000)+1)
