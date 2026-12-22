"""Rejoin the two verified runs into a root x budget x margin panel."""
from pathlib import Path
import sys
import numpy as np
from pipeline import GRID, completed, require
import grid_report
import deep_report

BUDGETS = GRID + tuple(deep_report.CAPS[1:])
M = grid_report.M
ANCHORS = np.array([0,3,7])


def extract(base):
    x = np.full((10000,12,8,9),np.nan)
    ids = []
    def shallow(i,job,off,lanes,full):
        ids.append(job['id'])
        x[i,:6,:,:6] = np.array(full).transpose(1,0,2)
        for j,b in enumerate(GRID):
            x[i,j,:,6] = len(off['trace'] if b==320000 else completed(off['trace'],b))
    split,phase,old,_ = grid_report.collect(base/'fp-margin-grid-20261221',shallow)
    x[:,5,:,7] = old[:,:,6]
    def deep(i,job,lanes,table):
        require(ids[i]==job['id'],i)
        for j,b in enumerate(deep_report.CAPS):
            t = lanes[0]['trace']
            d = len(t if b==1280000 else completed(t,b))
            for k,m in enumerate(ANCHORS):
                h,p,g,c,n,_,actual = table[j][k]
                row = [h,p,abs(c),g,c,n,d,actual]
                if not j:
                    np.testing.assert_allclose(x[i,5,m,:8],row,atol=1e-8)
                else:
                    x[i,j+5,m,:8] = row
    a,b,flags,_,adj,fixed = deep_report.collect(base/'fp-deep-analysis-20261222',deep)
    require(np.array_equal(a,split) and np.array_equal(b,phase),'split')
    x[:,:,:,8] = x[:,:,:,7]-x[:,:,:,5]
    require(np.isfinite(x[~flags,:6,:,:7]).all(),'incomplete shallow')
    require(np.isfinite(x[~flags,6:,:,:7][:,:,ANCHORS]).all(),'incomplete deep')
    np.savez(base/'fp-model-20261222/panel.npz',split=split,phase=phase,flags=flags,
             x=x,adj=adj,fixed=fixed,ids=ids)


if __name__=='__main__':
    extract(Path(sys.argv[1]))
