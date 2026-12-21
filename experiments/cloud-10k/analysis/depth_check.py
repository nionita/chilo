"""Exploratory paired diagnostics on the 10k shallow sample."""
import sys
from pathlib import Path
import numpy as np
from pipeline import jobs, load, require
from model import metrics, bootstrap, bounds, DIRECT


def main(folder):
    groups = {'dev':[], 'val':[]}
    moves = 0
    for i,job in enumerate(jobs(folder)):
        data = load(folder/f'{i:04d}.json',job)
        for u,labels in data['scores'].items():
            require(len(labels)==2 and all(q['pv'][0]==u and q['nodes']>0 for q in labels),i)
            moves += 1
        depth = [job['pairs'][3*j][2] for j in DIRECT]
        groups[job['split']].append((job['phase'],depth,metrics(job,data,1)[DIRECT]))
    print('moves',moves)
    for split,rows in groups.items():
        phases,d,x = map(np.array,zip(*rows))
        y = x[:,1,:,6]
        primary = y[:,0]
        print(split,'changed utility',np.count_nonzero(primary),'positive',sum(primary>0),
              'negative',sum(primary<0))
        loo = (primary.sum()-primary)/(len(primary)-1)
        print('leave one out',loo.min(),loo.max())
        diff = np.column_stack([primary-y[:,1],primary-y[:,2]])
        draws = bootstrap(diff,phases,4000,20261221+int(split=='val'))
        for j,m in enumerate([174,750]):
            print('0 minus',m,bounds(draws[:,j]))
        for name,mask in [('<=7',d<=7),('8',d==8),('9',d==9),('10+',d>=10)]:
            # One equal weight per root within each bin, averaging repeated caps.
            n = mask.sum(1)
            selected = n>0
            values = (x[:,:,0,:]*mask[:,:,None]).sum(1)[selected]/n[selected,None]
            print(name,len(values),'H P G D N I actual',values.mean(0).round(4),
                  'actual 95%',bounds(bootstrap(values[:,6],phases[selected],4000)))


if __name__=='__main__':
    main(Path(sys.argv[1]))
