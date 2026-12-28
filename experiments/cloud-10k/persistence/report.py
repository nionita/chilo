"""Paired root bootstrap. B and D here are lane names."""
import json,sys
from pathlib import Path
import numpy as np
import chess.engine
from grade import setup,grader
from model import bootstrap,bounds
from pipeline import verified,require

def compare(y):
    a,b,c,d,e,f,g=y.T
    return np.array([a-b,c-d,e-f,g-e,(c-d)-(a-b),(e-f)-(c-d),c-a,e-c]).T


def stats(y,strata):
    v=bootstrap(y,strata,4000,20261228)
    for i,name in enumerate(('A-B','C-D','E-F','G-E','interaction','D5 interaction','C-A','E-C')):
        print(name,*[bounds(x) for x in (v[:,0,i],v[:,1,i],v[:,1,i]-v[:,0,i])])


def report(out,stage):
    setup()
    require(stage in (0,1,2),'stage')
    verified(out/'contract','c30320cdf0c43f16b7d54d538089911790c9467819865e8cff32926a40b7bf56')
    lines=verified(out/'queue',grader.QUEUE).splitlines()
    verified(out/'panel.npz','5c7372add921f23f33619d07cbc36d46c1b28c8c70d40ed1b34a1b353f784487')
    panel=np.load(out/'panel.npz')
    labels=[]
    actual=[]
    completed=[]
    gain=[]
    for line in lines:
        job=json.loads(line)
        r=job['root']
        labels.append([r['phase'],r['split']])
        if not stage:continue
        scores=job['scores']
        for k in range(1,stage+1):
            saved=grader.result(out,line,k)
            scores.update(saved['scores'])
        ply=chess.Board(r['fen']).ply()
        def u(m):
            q=scores[m]
            return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=ply).expectation() if q['cp'] is not None else 100.*(q['mate']>0)
        def values(moves):
            return [0.]*7 if len(set(moves))==1 else [u(m) for m in moves]
        actual.append([compare(np.array(values(m))) for m in job['actual']])
        if stage==2:
            ref=saved['ref']
            completed.append([compare(np.array(values([m for h,m in group]))) for group in job['last']])
            gain.append([compare(np.array(values([ref[h-1][1] for h,m in group]))) if max(h for h,m in group)<=len(ref) else np.full(8,np.nan) for group in job['last']])
    phase,split=np.array(labels).T
    strata=np.char.add(phase,split)
    depths=panel['depth']
    ok=depths.max((1,2))<64
    print('Non-ceiling roots',ok.sum())
    if not stage:
        print('depth 320k, 1280k, delta')
        stats(compare(depths[ok].transpose(0,2,1)),strata[ok])
        for t in (0,1):
            arr=panel['cells'][ok,:,t,2]
            print('D3 cap',t,'cuts/root, censor, reached/uncensored, only/reached, always/parent, raised/searched, first depth4 cut/searched')
            for k,name in enumerate('ABCDEFG'):
                a=arr[:,k].sum(0)
                reach=a[7]+a[8]
                print(name,np.round([a[0]/len(arr),a[3]/a[2],reach/(a[2]-a[3]),a[7]/reach,a[10]/(a[6]+reach),a[11]/a[8]],6),panel['next4'][ok,k,t].sum(0))
            x=bootstrap(arr[:,:,[7,8]],strata[ok],4000,20261228)
            p=x[:,:,0]/x.sum(2)
            for i,j in [(2,0),(3,1),(4,2),(5,3),(6,4)]:
                print('recut-only','ABCDEFG'[i]+'-'+'ABCDEFG'[j],bounds(p[:,i]-p[:,j]))
            for i in [0,2,4,6]:
                for start,stop in [(1,4),(4,7),(7,65)]:
                    a=panel['ply'][i,t,start:stop].sum(0)
                    print('ply incl ceilings','ABCDEFG'[i],start,stop-1,'only/searched',a[7:9])
            print('D3 unique,censored,recut-only,searched,raised per root',arr.mean(0)[:,[2,3,7,8,11]].round(2))
            print('raw cuts by depth',panel['cells'][ok,:,t,:,0].mean(0).round(1))
        return
    print('Actual pp')
    actual=np.array(actual)
    stats(actual,strata)
    for col in actual[:,:,4].T:
        tail=np.argsort(-abs(col))[:10]
        print('interaction nonzero, severe, mean excluding top ten absolute',
              np.count_nonzero(col),sum(abs(col)>=25),np.delete(col,tail).mean())
    for s in ('dev','val'):
        print(s,'interaction',actual[split==s,:,4].mean(0))
    if stage==2:
        gain=np.array(gain)
        ok &= np.isfinite(gain).all((1,2))
        print('common roots',ok.sum())
        completed=np.array(completed)
        damage=gain-completed
        partial=actual-completed
        require(np.allclose((gain-damage+partial)[ok],actual[ok]),'accounting')
        print('interaction common actual',actual[ok,:,4].mean(0))
        for label,x in [('G via D2',gain),('D',damage),('N',completed),('I',partial)]:
            print(label)
            stats(x[ok],strata[ok])

if __name__=='__main__':
    report(Path(sys.argv[1]),int(sys.argv[2]))
