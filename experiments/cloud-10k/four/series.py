"""One independent fastchess process per color-swapped opening pair."""
import concurrent.futures as cf
import fcntl, hashlib, json, math, os, re, subprocess, sys, tarfile, tempfile, time
from pathlib import Path


def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def atomic(path,data):
    tmp=path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,path)


def tags(pgn,k):
    return re.findall(r'^\['+k+r' "([^"]*)"\]$',pgn,re.M)


def validate(i,pgn):
    a,b=arms[i%len(arms)]
    w=tags(pgn,'White')
    check(sorted(w)==sorted([a,b]) and tags(pgn,'Black')==w[::-1],i)
    check([s.split()[:4] for s in tags(pgn,'FEN')]==[book[i//len(arms)].split()]*2,i)
    res=tags(pgn,'Result')
    check(len(res)==2 and len(tags(pgn,'Termination'))==2,i)
    check(all(t in ('normal','time forfeit') for t in tags(pgn,'Termination')),tags(pgn,'Termination'))
    return sum({'1-0':2,'1/2-1/2':1,'0-1':0}[r if color==a or r=='1/2-1/2' else r[::-1]] for r,color in zip(res,w))


def play(i):
    if Path('STOP').exists():
        return
    a,b=arms[i%len(arms)]
    with tempfile.TemporaryDirectory(dir='work') as d:
        folder=Path(d)
        epd=folder/'pair.epd'
        epd.write_text(book[i//len(arms)]+'\n')
        p=folder/'games.pgn'
        args=['./fastchess','-config','outname='+str(folder/'state.json')]
        for player in (a,b):
            args+=['-engine','cmd=./'+player,'args=--weights ./net.bin','name='+player]
        args+=['-each']+cfg['each']+['-openings','file='+str(epd),'format=epd','order=sequential',
               '-srand',str(cfg['seed']+i),'-rounds','1','-games','2','-concurrency','1',
               '-pgnout','file='+str(p),'notation=san','nodes=true','nps=true','timeleft=true']
        q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,pass_fds=(lock.fileno(),),timeout=7200)
        if q.returncode or b'Finished match' not in q.stdout:
            Path('STOP').touch()
            raise RuntimeError(q.stdout[-2000:])
        data=p.read_bytes()
        score=validate(i,data.decode())
        atomic(Path('pairs')/f'{i:05}.pgn',data)
        atomic(Path('pairs')/f'{i:05}.sha',sha(key+str(i).encode()+data).encode())
        return score


def summary():
    for (a,b),c in zip(arms,counts):
        n=sum(c)
        if not n:
            continue
        p=sum(j*x for j,x in enumerate(c))/(4*n)
        elo=400*math.log10(p/(1-p)) if 0<p<1 else None
        print(a,b,n,c,'score %.4f'%p,'Elo',None if elo is None else round(elo,2))


def main():
    global lock,key,arms,book,cfg,counts
    os.chdir(Path(__file__).resolve().parent)
    mode=sys.argv[1]
    check(mode in ('start','resume','verify','collect','status'),'mode')
    lock=open('series.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    subprocess.run(['sha256sum','--check','--status','SHA256SUMS'],check=True)
    key=sha(Path('SHA256SUMS').read_bytes()).encode()
    cfg=json.loads(Path('manifest.json').read_text())
    book=Path('openings.epd').read_text().splitlines()
    arms=cfg['arms']
    counts=[[0]*5 for _ in arms]
    n=len(book)*len(arms)
    check(len(set(book))==len(book)==cfg['pairs'],n)
    print(time.ctime(),cfg['name'],cfg['each'],n,'pairs',cfg['workers'],'workers',flush=True)
    contract=Path('contract')
    if mode=='verify':
        return
    if mode=='start':
        check(not contract.exists() and not Path('pairs').exists(),'use resume')
        atomic(contract,key)
    check(contract.read_bytes()==key,'contract')
    for path in ('pairs','work'):
        Path(path).mkdir(exist_ok=True)
    pending=[]
    for i in range(n):
        path=Path('pairs')/f'{i:05}.pgn'
        receipt=path.with_suffix('.sha')
        if not receipt.exists():
            if path.exists():
                os.rename(path,'work/uncommitted-%05d-%d.pgn'%(i,time.time_ns()))
            pending.append(i)
            continue
        data=path.read_bytes()
        check(receipt.read_text()==sha(key+str(i).encode()+data),i)
        counts[i%len(arms)][validate(i,data.decode())]+=1
    print(n-len(pending),'verified pairs')
    summary()
    if mode=='status':
        return
    if mode=='collect':
        check(not pending,'unfinished')
        out=Path('/tmp')/(cfg['name']+'-results.tgz')
        check(not out.exists(),str(out))
        with tarfile.open(out.with_suffix('.part'),'w:gz') as f:
            for name in ('contract','SHA256SUMS','manifest.json','openings.epd','pairs','progress.log'):
                f.add(name)
        os.rename(out.with_suffix('.part'),out)
        print(sha(out.read_bytes()),out)
        return
    check(not Path('STOP').exists(),'clear STOP before resume')
    start=last=time.monotonic()
    done=0
    with cf.ThreadPoolExecutor(cfg['workers']) as pool:
        it=iter(pending)
        active={}
        while True:
            while len(active)<cfg['workers'] and not Path('STOP').exists():
                i=next(it,None)
                if i is None:
                    break
                active[pool.submit(play,i)]=i
            if not active:
                break
            for f in cf.wait(active,timeout=60,return_when=cf.FIRST_COMPLETED).done:
                i=active.pop(f)
                v=f.result()
                if v is not None:
                    counts[i%len(arms)][v]+=1
                    done+=1
            now=time.monotonic()
            if now-last>=60 or done==1 or done==len(pending):
                left=len(pending)-done
                print(time.ctime(),n-left,'/',n,'pairs, ETA hours',round((now-start)*left/done/3600,2) if done else '?')
                summary()
                sys.stdout.flush()
                last=now
    print('Complete' if done==len(pending) else 'Paused, use resume')


if __name__=='__main__':
    main()
