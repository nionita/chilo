"""One fixed-node pair at a time, replaying the SPRT from verified PGNs."""
import fcntl,json,os,shutil,subprocess,sys,tarfile,time
from pathlib import Path
import series as s
from series import check,sha,atomic,tags


def setup():
    s.cfg=json.loads(Path('manifest.json').read_text())
    s.key=sha(Path('SHA256SUMS').read_bytes()).encode()
    s.book=Path('openings.epd').read_text().splitlines()
    s.arms=s.cfg['arms']
    check(len(s.book)==len(set(s.book))==s.cfg['pairs'],'opening count')
    check('avx2' in Path('/proc/cpuinfo').read_text().split(),'AVX2 required')
    for dst,(name,digest) in s.cfg['reuse'].items():
        p=Path(dst)
        if not p.exists():
            src=Path('../chilo-fp-four-20261223')/name
            check(src.is_file() and sha(src.read_bytes())==digest,'Need verified sibling file '+str(src))
            shutil.copy2(src,p.with_suffix('.copy'))
            p.with_suffix('.copy').replace(p)
        check(sha(p.read_bytes())==digest,dst)
    for name in ['fastchess','d300','d0','stats']:
        check(os.access(name,os.X_OK),name)
    for engine in s.arms[0]:
        info=subprocess.check_output(['./'+engine,'--weights','net.bin'],input='uci\nisready\nquit\n',text=True,timeout=20)
        check('uciok' in info and 'readyok' in info,engine)
    print(time.ctime(),s.cfg['name'],s.cfg['each'],len(s.book),'pairs maximum, normalized [0,5]')


def read_pair(i):
    path=Path(f'pairs/{i:05}.pgn')
    data=path.read_bytes()
    check(path.with_suffix('.sha').read_text()==sha(s.key+str(i).encode()+data),i)
    text=data.decode()
    score=s.validate(i,text)
    check(tags(text,'Termination')==['normal']*2 and tags(text,'TimeControl')==['-']*2,i)
    points=[]
    for w,r in zip(tags(text,'White'),tags(text,'Result')):
        v={'1-0':2,'1/2-1/2':1,'0-1':0}[r]
        points.append(v if w=='d300' else 2-v)
    check(sum(points)==score,i)
    return points


def add(proc,i):
    print(*read_pair(i),file=proc.stdin,flush=True)
    stats=json.loads(proc.stdout.readline())
    check(stats['pairs']==i+1,'statistics count')
    if stats['decision']=='continue' and i+1==len(s.book):
        stats['decision']='cap-inconclusive'
    return stats


def show(st):
    print(time.ctime(),st['pairs'],'/',len(s.book),'pairs, D300 vs D0',
          st['pentanomial'],'W/D/L',st['wins'],st['draws'],st['losses'],
          'Elo',round(st['elo'],2) if st['elo'] is not None else '-',
          'LLR',round(st['llr'],4),'[-2.9444, 2.9444]',st['decision'])


def collect(n):
    target=Path('/tmp')/(s.cfg['name']+'-results.tgz')
    check(not target.exists(),str(target)+' already exists')
    tmp=target.with_suffix('.partial')
    with tarfile.open(tmp,'w:gz') as f:
        for name in ('manifest.json','contract','SHA256SUMS','result.json','openings.epd','progress.log'):
            f.add(name)
        for i in range(n):
            for suffix in ('pgn','sha'):
                f.add(f'pairs/{i:05}.{suffix}')
    tmp.replace(target)
    print(sha(target.read_bytes()),target)


def main(mode,proc):
    contract=Path('contract')
    if mode=='start':
        check(not contract.exists() and not Path('pairs').exists(),'use resume')
        atomic(contract,s.key)
    check(contract.read_bytes()==s.key,'changed contract')
    for name in ('work','pairs'):
        Path(name).mkdir(exist_ok=True)
    counts=sorted(Path('pairs').glob('*.sha'))
    n=len(counts)
    check(n<=len(s.book),'overflow')
    st={'decision':'continue'}
    for i in range(n):
        check(st['decision']=='continue','records past SPRT boundary')
        st=add(proc,i)
    print(n,'verified pairs')
    if n:show(st)
    if mode=='status':return
    if mode=='collect':
        check(st['decision']!='continue','unfinished')
        check(json.loads(Path('result.json').read_text())==st,'terminal receipt')
        collect(n)
        return
    start=time.monotonic()
    while st['decision']=='continue':
        if Path('STOP').exists():
            print('Paused before pair',n+1)
            return
        path=Path(f'pairs/{n:05}.pgn')
        if path.exists():
            path.rename(f'work/uncommitted-{n}-{time.time_ns()}.pgn')
        if s.play(n) is None:
            print('Paused')
            return
        st=add(proc,n)
        n+=1
        show(st)
        print('ETA hours to cap',round((len(s.book)-n)*(time.monotonic()-start)/(n-len(counts))/3600,2)
              if st['decision']=='continue' else 0)
    atomic(Path('result.json'),json.dumps(st,sort_keys=True,indent=2).encode())
    print('Complete',st['decision'])


if __name__=='__main__':
    mode=sys.argv[1]
    check(mode in ('check','start','status','resume','collect'),'unknown command')
    s.lock=open('match.lock','a')
    fcntl.flock(s.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    setup()
    if mode!='check':
        with subprocess.Popen(['./stats'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
            main(mode,proc)
