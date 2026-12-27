"""Audit the 240k or 40+0.4 series and resample opening triples."""
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tarfile
import numpy as np
import series as s


def cloud_files(archive):
    s.check(s.sha(archive.read_bytes())=='6d42fd31ed4f697f162f74e8325383cdfb10ea70bf7a4b845e27c6643f7e81a1','archive')
    files={}
    with tarfile.open(archive,'r|gz') as f:
        for m in f:
            if m.isdir() and m.name=='pairs':
                continue
            s.check(m.isfile() and m.name not in files,m.name)
            files[m.name]=f.extractfile(m).read()
    return files


def report(pkg, archive=None):
    if archive:
        files=cloud_files(archive)
        expected=b'eddd8188b0c851e29e9ec3e36d8b23040e7425bf57228afb11cc3c04e3960437'
    else:
        expected=b'8ea0ae767b58555e1cff305acd88465edc13792eabe74cbe89f084ecca6e6b84'
        files={name:(pkg/name).read_bytes() for name in
               ['contract','SHA256SUMS','manifest.json','openings.epd','progress.log']}
        files.update({'pairs/'+p.name:p.read_bytes() for p in (pkg/'pairs').iterdir()})
    key=s.sha(files['SHA256SUMS']).encode()
    s.check(files.pop('contract')==key==expected,'contract')
    for line in files['SHA256SUMS'].decode().splitlines():
        digest,name=line.split()
        s.check(s.sha((pkg/name).read_bytes())==digest,name)
    cfg=json.loads(files['manifest.json'])
    s.arms=cfg['arms']
    s.book=files['openings.epd'].decode().splitlines()
    for name in ('manifest.json','openings.epd','SHA256SUMS'):
        s.check(files.pop(name)==(pkg/name).read_bytes(),name)
    n=cfg['pairs']
    s.check(len(set(s.book))==len(s.book)==n,'openings')
    log=files.pop('progress.log').decode().splitlines()
    s.check(log[-1]=='Complete','unfinished')
    scores=np.empty((n,3),int)
    depths=np.empty((n,3,2))
    wl=np.zeros((3,3),int)
    terms=Counter()
    for i in range(3*n):
        k,j=divmod(i,3)
        data=files.pop(f'pairs/{i:05}.pgn')
        s.check(files.pop(f'pairs/{i:05}.sha')==s.sha(key+str(i).encode()+data).encode(),i)
        text=data.decode()
        scores[k,j]=s.validate(i,text)
        terms.update(s.tags(text,'Termination'))
        games=text.strip().split('[Event ')[1:]
        s.check(len(games)==2,i)
        for game in games:
            s.check(s.tags(game,'TimeControl')==(['-'] if archive else ['40+0.4']),i)
            white=s.tags(game,'White')[0]
            r=s.tags(game,'Result')[0]
            s.check(game.strip().endswith(r),i)
            value={'1-0':2,'1/2-1/2':1,'0-1':0}[r]
            wl[j,value if white==s.arms[j][0] else 2-value]+=1
            color=white if s.book[k].split()[1]=='w' else s.tags(game,'Black')[0]
            first=game.split('\n\n',1)[1].split('{',1)[1].split('}',1)[0]
            match=re.search(r'/(\d+) ',first)
            depths[k,j,s.arms[j].index(color)]=int(match[1]) if match else np.nan
    s.check(not files,'extra records')
    print(terms)
    rng=np.random.default_rng(20261227)
    draws=np.vstack([rng.integers(n,size=(200,n),dtype=np.int32) for _ in range(100)])
    def elo(p):
        return 400*np.log10(p/(1-p))
    for j,(a,b) in enumerate(s.arms):
        p=scores[:,j]/4
        counts=np.bincount(scores[:,j],minlength=5).tolist()
        s.check(log[j-4].startswith(f'{a} {b} {n} {counts} '),j)
        e=elo(p[draws].mean(1))
        d=depths[:,j,0]-depths[:,j,1]
        print(a,b,'WDL',wl[j,::-1],counts,p.mean(),elo(p.mean()),'95 and Bonferroni',
              np.percentile(e,[2.5,97.5,2.5/3,100-2.5/3]))
        print('depth',np.isfinite(d).sum(),np.nanmean(depths[:,j],0),np.nanmean(d),
              np.nanpercentile(np.nanmean(d[draws],1),[2.5,97.5]))


if __name__=='__main__':
    report(*map(Path,sys.argv[1:]))
