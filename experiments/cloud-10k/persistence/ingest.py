"""Audit persistence return and join the previous D2 traces and move grades."""
import gzip,json,sys,tarfile
from pathlib import Path
from collections import Counter
import numpy as np
from run import ORDER,validate,require,sha,encode
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'analysis'))
from grid_finish import QUEUE,result
from grid_check import CONTRACT
from pipeline import verified

SOURCE='ef79f9c267c423abb894c37de0acb3aa86cb38def374a022d8a3fb62577285ff'
KEY='8da0922e235d3f106b9011de0d327e7a4ab4ad068866d95bdf65e66f8740c678'

def ingest(out,archive):
    base=out.parent
    pkg=base/'cloud-packages/chilo-fp-persistence-20261227'
    manifest=verified(pkg/'manifest.json',KEY)
    cfg=json.loads(manifest)
    for k,h in (cfg['files']|cfg['inputs']).items():
        verified(pkg/k,h)
    roots=json.loads((pkg/'roots.json').read_bytes())
    grid=base/'fp-deep-grid-20261223'
    verified(grid/'contract',CONTRACT)
    lines=verified(grid/'queue',QUEUE).splitlines()
    verified(archive,SOURCE)
    stats=Counter()
    cells=np.zeros((10000,7,2,5,12),dtype=np.int64)
    depth=np.zeros((10000,7,2),dtype=int)
    next4=np.zeros((10000,7,2,2),dtype=int)
    ply=np.zeros((7,2,65,12),dtype=np.int64)
    with tarfile.open(archive,'r|gz') as f, (out/'queue.tmp').open('wb') as stream:
        def take(name):
            m=f.next()
            require(m and m.name==name and m.isfile() and m.size<2000000,name)
            return f.extractfile(m).read()
        require(take('manifest.json')==manifest and take('run/contract')==KEY.encode(),'contract')
        for i,(root,line) in enumerate(zip(roots,lines,strict=True)):
            x=json.loads(gzip.decompress(take(f'run/{i:04d}.json.gz')))
            check=x.pop('checksum')
            job=json.loads(line)
            require(sha(encode(x))==check and x['contract']==KEY and x['id']==root['id']
                    and job['index']==i and job['root']==root,i)
            scores=job['scores']
            for stage in [1,2]:
                old=result(grid,line,stage)
                scores.update(old['scores'])
            ref=old['ref']
            acts=[[],[]]
            last=[[],[]]
            for j,(r,(k,b)) in enumerate(zip(x['results'],ORDER,strict=True)):
                validate(r,k,b)
                a,t=divmod(j,2)
                if t:
                    prefix=x['results'][j-1]['trace']
                    require(prefix==r['trace'][:len(prefix)],(i,k))
                if a<2:
                    prior=job['lanes'][1 if a==0 else 5]
                    require(prior['lane']==(0 if a==0 else 300) and
                            r['decision'][1]==job['actual'][t][1 if a==0 else 5],(i,k,b))
                    if t:
                        require(all(prior[v]==r[v] for v in prior if v!='lane'),(i,k))
                for d,p,*values in r['cells']:
                    cells[i,a,t,d-1]+=values
                    if d==3: ply[a,t,p]+=values
                for d,p,delay,target,n in r['next']:
                    if d==3 and abs(target)==4:
                        next4[i,a,t,int(target>0)]+=n
                h=len(r['trace'])
                depth[i,a,t]=h
                acts[t].append(r['decision'][1])
                last[t].append([h,r['trace'][-1][1]])
                stats['ceilings']+=r['depth_limit']
                stats['searches']+=1
            moves=set()
            for group in acts:
                if len(set(group))>1: moves.update(group)
            stats.update(roots=1,seconds=x['seconds'],missing=len(moves-scores.keys()),
                         extend=int(depth[i].max()>len(ref)))
            stream.write(encode(dict(index=i,root=root,actual=acts,last=last,ref=ref,
                scores=scores,target=int(depth[i].max()),source=check))+b'\n')
            if i%1000==999:print(stats)
        require(f.next() is None and stats['roots']==10000,'coverage')
    np.savez_compressed(out/'panel.npz',cells=cells,depth=depth,next4=next4,ply=ply)
    (out/'queue.tmp').replace(out/'queue')
    for name in ('panel.npz','queue'):print(name,sha((out/name).read_bytes()))

if __name__=='__main__':
    ingest(*map(Path,sys.argv[1:]))
