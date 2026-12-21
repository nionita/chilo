import re,json
from pathlib import Path
import numpy as np
from collections import defaultdict, Counter
rng=np.random.default_rng(20261230)
for folder,candidate,elo in [('g4-fp1-250-vs-off-20261219','Chilo-D1-250',20.91),('g4-d2-300-vs-d1-250-20261220','Chilo-D2-300',29.80)]:
    path=Path.home()/'fastchess/sprt-runs'/folder
    state=json.load(open(path/'fastchess_state.json'))
    games=(path/'games.pgn').read_text().split('[Event ')[1:]
    pairs=defaultdict(list)
    totals=Counter()
    for game in games:
        h=dict(re.findall(r'^\[(\w+) "([^"]*)"',game,re.M))
        assert h['Termination']=='normal'
        white=h['White']==candidate
        result={'1-0':2,'1/2-1/2':1,'0-1':0}[h['Result']]
        score=result if white else 2-result
        totals[score]+=1
        fen=h['FEN']
        pieces=sum(c.isalpha() for c in fen.split()[0])
        turn=fen.split()[1]=='w'
        a=np.zeros((2,6,6))
        moves=re.findall(r'(\S+) \{[^{}]*?/([0-9]+) ([0-9.]+)s, tl=[^,]*, n=(\d+), nps=',game)
        assert len(moves)==int(h['PlyCount']),(h,len(moves))
        for j,(m,d,tm,n) in enumerate(moves):
            d=int(d)
            if d>0:
                v=[1,d,int(n),float(tm),d>=10,d>=12]
                side=int(turn==white)
                a[side,0]+=v
                a[side,1 if pieces>=26 else 2 if pieces>=13 else 3]+=v
                if j==0:a[side,4]+=v
                if j<20:a[side,5]+=v
            pieces-=int('x' in m)
            turn=not turn
        pairs[h['Round']].append((fen,white,score,a))
    assert all(len(p)==2 and p[0][0]==p[1][0] and p[0][1]!=p[1][1] for p in pairs.values())
    print(folder,len(games),totals,Counter(sum(g[2] for g in p) for p in pairs.values()))
    x=np.array([p[0][3]+p[1][3] for p in pairs.values()])
    w=np.vstack([np.ones(len(x)),rng.multinomial(len(x),np.full(len(x),1/len(x)),3000)])
    for i,name in enumerate(('all','26+','13-25','<=12','first','first20')):
        z=(w@x[:,:,i,:].reshape(len(x),-1)).reshape(len(w),2,6)
        mean=z[:,:,1:]/z[:,:,:1]
        delta=mean[:,1,0]-mean[:,0,0]
        print(name,mean[0].round(4).tolist(),round(delta[0],4),np.percentile(delta[1:],[2.5,97.5]).round(3),'ratio',round(elo/delta[0],2))
