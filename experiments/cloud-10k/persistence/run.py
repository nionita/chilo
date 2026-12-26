"""One worker, one process per independent search. Resume even mid-root."""
import argparse, fcntl, gzip, hashlib, json, os, subprocess, tarfile, time
from pathlib import Path

LANES = dict(A=[250,300,0], B=[250,300,300], C=[250,300,0,376],
             D=[250,300,300,376], E=[250,300,0,376,752],
             F=[250,300,300,376,752], G=[250,300,450,600,750])
CAPS = [320000,1280000]
ORDER = [(k,b) for k in LANES for b in CAPS]


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode()


def probe(root,k,b,exe='./probe'):
    m=LANES[k]
    cmd=[exe,'weights.bin',*map(str,m+[501,752][len(m)-3:]),'0','5','3']
    request='\n'.join([f'{len(m)} 64 {b} 0 0 - 0 0',root['start_fen'],root['fen'],' '.join(root['history']),''])
    raw=subprocess.check_output(cmd,input=request,text=True,timeout=600)
    lines=raw.splitlines()
    tag,u,s,h,total,n,_,q,*cuts=lines.pop().split()
    partial,lower,t,c,move=lines.pop().split()
    require(tag=='result' and partial=='partial',raw[-400:])
    trace,cells,nxt=[],[],[]
    for line in lines:
        label,*rest=line.split()
        if label in ('cell','next'):
            (cells if label=='cell' else nxt).append(list(map(int,rest)))
        else:
            require(int(label)==len(trace)+1,'iteration')
            trace.append([int(rest[0]),rest[1],int(rest[2])])
    require(trace and trace[-1][0]==int(n),'completed nodes')
    return dict(lane=k,budget=b,trace=trace,decision=[int(h),u,int(s)],nodes=int(total),
                qnodes=int(q),cuts=list(map(int,cuts)),lower_bound=bool(int(lower)),
                interrupted=[int(t),int(c),move],depth_limit=len(trace)==64,cells=cells,next=nxt)


def validate(r,k,b):
    trace=r['trace']
    lo=r['lower_bound']
    h=len(trace)
    require((r['lane'],r['budget'])==(k,b) and 0<h<=64 and r['depth_limit']==(h==64)
            and trace[-1][0]<=r['nodes']<=b and (r['nodes']==b or h==64)
            and all(a[0]<z[0] for a,z in zip(trace,trace[1:]))
            and r['decision'][0]==h+lo and (lo or trace[-1][1:]==r['decision'][1:])
            and (not lo or (r['interrupted'][0]==h+1 and r['interrupted'][1]>0)), 'search contract')
    cuts=[0]*5
    totals={}
    for d,p,allcuts,full,unique,last,same,absent,blocked,only,searched,again,always,raise_count in r['cells']:
        require(1<=d<=len(LANES[k]) and p>0 and (d,p) not in totals and
                allcuts>=full>=unique==last+absent+blocked+only+searched and
                0<=same<=unique-last and 0<=always<=only<=again<=only+searched and
                0<=raise_count<=searched,'persistence counts')
        totals[d,p]=only+searched
        cuts[d-1]+=allcuts
    for d,p,gap,target,count in r['next']:
        require(0<gap<h and target and count>0,'transition')
        totals[d,p]-=count
    require(not any(totals.values()) and r['cuts']==cuts,'totals')


def atomic(path,data):
    tmp=path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def setup(cfg):
    require('avx2' in Path('/proc/cpuinfo').read_text().lower().split(),'Linux AVX2 required')
    require(cfg['lanes']==LANES and cfg['caps']==CAPS,'config')
    for name,digest in cfg['inputs'].items():
        dst=Path(name)
        if not dst.exists():
            for old in ['chilo-fp-deep-grid-20261222','chilo-fp-deep-20261221','chilo-fp-10k-20261221']:
                source=Path('..')/old/name
                if source.is_file() and sha(source.read_bytes())==digest:
                    atomic(dst,source.read_bytes())
                    break
        require(dst.is_file() and sha(dst.read_bytes())==digest,'Missing or changed input '+name+' (see README.md)')
    roots=json.loads(Path('roots.json').read_bytes())
    require(len(roots)==len({r['id'] for r in roots})==10000,'roots')
    for k,digest in cfg['checks'].items():
        x=probe(roots[0],k,30000)
        validate(x,k,30000)
        require(sha(encode(x))==digest,'smoke parity '+k)
    return roots


def record(path,contract,root):
    if not path.exists():
        return dict(contract=contract,id=root['id'],results=[],seconds=0)
    x=json.loads(gzip.decompress(path.read_bytes()))
    digest=x.pop('checksum')
    require(sha(encode(x))==digest and x['contract']==contract and x['id']==root['id']
            and 0<len(x['results'])<=len(ORDER),str(path))
    for j,r in enumerate(x['results']):
        validate(r,*ORDER[j])
        if j%2:
            short=x['results'][j-1]['trace']
            require(r['trace'][:len(short)]==short,'prefix')
    return x


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['check','pilot','full','collect'])
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    lock=Path('series.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    cfg=json.loads(Path('manifest.json').read_bytes())
    roots=setup(cfg)
    print('Checks passed. 10000 histories, seven policies, two budgets, one worker.')
    if args.mode=='check':
        return
    if args.mode=='pilot':
        roots=roots[:3]
    out=Path('run')
    contract=sha(Path('manifest.json').read_bytes())
    if not args.resume and args.mode!='collect':
        out.mkdir()
        atomic(out/'contract',contract.encode())
    require((out/'contract').read_text()==contract,'run mismatch')
    paths=[out/f'{i:04d}.json.gz' for i in range(len(roots))]
    saved=ceiling=0
    pending=[]
    for i,(path,root) in enumerate(zip(paths,roots)):
        x=record(path,contract,root)
        saved+=len(x['results'])
        ceiling+=sum(r['depth_limit'] for r in x['results'])
        if len(x['results'])<len(ORDER):
            pending.append((path,root))
        if (i+1)%1000==0:
            print('Checked',i+1,'roots')
    total=len(roots)*len(ORDER)
    print(saved,'/',total,'saved, depth ceilings',ceiling)
    if args.mode=='collect':
        require(not pending,'full run incomplete')
        target=Path('/tmp')/(cfg['name']+'-results.tgz')
        require(not target.exists(),'archive already exists')
        tmp=target.with_suffix('.partial')
        with tarfile.open(tmp,'w:gz',compresslevel=1) as archive:
            for path in [Path('manifest.json'),out/'contract',*paths]:
                archive.add(path)
        tmp.replace(target)
        print(subprocess.check_output(['sha256sum',str(target)],text=True))
        return
    start=last=time.monotonic()
    count=saved
    for path,root in pending:
        x=record(path,contract,root)
        for k,b in ORDER[len(x['results']):]:
            if (out/'STOP').exists():
                print('Paused after',count,'searches')
                return
            before=time.monotonic()
            r=probe(root,k,b)
            validate(r,k,b)
            if b==CAPS[-1]:
                short=x['results'][-1]['trace']
                require(r['trace'][:len(short)]==short,'prefix '+root['id']+k)
            x['results'].append(r)
            x['seconds']+=time.monotonic()-before
            atomic(path,gzip.compress(encode(dict(x,checksum=sha(encode(x)))),compresslevel=1,mtime=0))
            count+=1
            ceiling+=r['depth_limit']
            now=time.monotonic()
            if now-last>=30 or count in (saved+1,total) or r['depth_limit']:
                print(time.ctime(),count,'/',total,root['id'],k,b,'ceilings',ceiling,
                      'ETA hours',round((now-start)*(total-count)/(count-saved)/3600,2))
                last=now
    print(args.mode,'complete',count,'searches, ceilings',ceiling)


if __name__=='__main__':
    main()
