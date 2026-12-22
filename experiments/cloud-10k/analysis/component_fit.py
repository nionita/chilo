"""D3 component fits on development roots and frozen 1.28M forecasts."""
from pathlib import Path
import json
import sys
import numpy as np
from component_data import M, ANCHORS, BUDGETS
from model import bootstrap, bounds

NEW = np.array([1,2,4,5,6])
SCALE = np.geomspace(10,10000,151)
FAMILIES = ('inverse','exp','sqrt','stretch')


def fit_shape(m,y,kind,anchor=False):
    powers = np.linspace(.25,1,31) if kind=='stretch' else [.5 if kind=='sqrt' else 1.]
    s,p = np.tile(SCALE,len(powers)),np.repeat(powers,len(SCALE))
    def basis(values):
        t = values/s[:,None]
        return 1/(1+t) if kind=='inverse' else np.exp(-t**p[:,None])
    z = basis(m)
    amp = np.full(len(z),y[0]) if anchor else (z@y)/(z*z).sum(1)
    j = np.argmin(((z*amp[:,None]-y)**2).sum(1))
    return amp[j]*basis(M)[j],np.array([amp[j],s[j],p[j]])


def rmse(a,b):
    return np.sqrt(np.mean(np.square(a-b),axis=0))


def value(adj,valid):
    d = np.arange(4,12)
    target = np.nanmean(adj,axis=0)
    y = np.nanmean(valid,axis=0)
    t = np.linspace(0,1,1001)
    z = np.exp(-t[:,None]*(d-4))
    amp = (z@target)/(z*z).sum(1)
    pred = z*amp[:,None]
    i = np.argmin(((pred-target)**2).sum(1))
    print('V dev/val',target.round(4),y.round(4),'exp amplitude/decay',amp[i],t[i])
    for name,p in [('flat',np.full(8,target.mean())),('linear',np.polyval(np.polyfit(d,target,1),d)),
                   ('inverse',1/d*(target@(1/d))/sum(1/d**2)),('exp',pred[i])]:
        print('V RMSE',name,rmse(p,y))
    return amp[i],t[i]


def diagnose(x,phase,amp,decay):
    # Compare average-depth valuation to the sum over actual signed ply transitions.
    t = x[:,:,[0,3,7]]
    h,p,ab,g,c,n,d = t[...,:7].transpose(3,0,1,2)
    pooled = bootstrap(np.stack([v.mean((1,2)) for v in (c,ab,g,h)],axis=1),phase,4000)
    print('pooled B k',bounds(pooled[:,0]/pooled[:,1]),bounds(pooled[:,2]/pooled[:,3]))
    effective = np.clip(d,4,12)
    stop = np.clip(d+h,4,12)
    f = lambda u: amp*np.exp(-decay*(u-4))/(1-np.exp(-decay))
    exposure = f(effective)-f(stop) if decay else amp*(stop-effective)
    print('fraction beyond V range',np.mean((d>12)|(d+h>12)|(d<4)|(d+h<4)))
    for j in [5,11]:
        a = np.column_stack([g[:,j,0],exposure[:,j,0],c[:,j,0],ab[:,j,0]])
        v = bootstrap(a,phase,4000)
        print(BUDGETS[j],'m0 G, exposure, G-exposure, B',bounds(v[:,0]),bounds(v[:,1]),
              bounds(v[:,0]-v[:,1]),bounds(v[:,2]/v[:,3]))
        for side in [1,-1]:
            mask = h[:,j,0]*side>0
            print('direction',side,'roots',mask.sum(),'H G',np.round([h[mask,j,0].mean(),g[mask,j,0].mean()],4))
    return exposure.mean(0)


def assess(train,test):
    # Withhold the five additional margins together. The same three anchors
    # are available at all twelve budgets. No withheld-margin shape fitting.
    shallow = train[:6,ANCHORS]
    actual = test[:6,NEW]
    for metric in (0,1):
        for kind in FAMILIES:
            pred = np.array([fit_shape(M[ANCHORS],r[:,metric],kind,True)[0][NEW] for r in shallow])
            print('withheld H/P',metric,kind,round(rmse(pred.ravel(),actual[:,:,metric].ravel()),6))
    def ratios(z):
        return z[...,3].sum()/z[...,0].sum(),z[...,2].sum()/z[...,1].sum(),z[...,4].sum()/z[...,2].sum()
    print('k A B anchors',ratios(train[:,ANCHORS]),ratios(test[:,ANCHORS]))
    return ratios(train[:,ANCHORS])


def run(folder):
    z = np.load(folder/'panel.npz')
    masks = [(z['split']==s)&~z['flags'] for s in ('dev','val')]
    dev,val = [z['x'][mask] for mask in masks]
    train,test = dev.mean(0),val.mean(0)
    amp,decay = value(*[z['adj'][mask] for mask in masks])
    k,A,B = assess(train,test)
    for mask,arr in zip(masks,(dev,val)):
        print('sample',len(arr))
        exposures = diagnose(arr,z['phase'][mask],amp,decay)
        print('mean actual G and D',arr[:,:,[0,3,7],3:5].mean(axis=(0,1)))
    # Fit linear trends in average completed control depth for the two
    # amplitudes. Calibrate scales per cap vs fixed shallow shapes.
    depth = train[:,0,6]
    trends = {}
    print('depth range',depth[[0,-1]])
    for metric,kind in [(0,'inverse'),(1,'sqrt')]:
        param = np.array([fit_shape(M[ANCHORS],y[ANCHORS,metric],kind,True)[1] for y in train])
        print('depth relation',kind,'intercept and slope about 9')
        for col in (0,1):
            print(np.polyfit(depth-9,param[:,col],1)[::-1].round(5),'observed endpoints',param[[0,-1],col])
        intercept,slope = np.polyfit(depth-9,np.log(param[:,1]),1)[::-1]
        scale = np.exp(intercept+slope*(depth[-1]-9)) if metric else param[:,1].mean()
        amplitude = np.polyval(np.polyfit(depth-9,param[:,0],1),depth[-1]-9)
        r = M[NEW]/scale
        trends[kind] = (amplitude/(1+r) if metric==0 else amplitude*np.exp(-np.sqrt(r))).tolist()
        print('trend parameters',kind,param[:,1].mean(),np.exp(intercept),slope)
        for size,idx,cols in [(6,slice(6,None),ANCHORS),(12,slice(6),NEW)]:
            # Extrapolate from shallow caps, or interpolate at omitted margins.
            target = test[idx][:,cols,metric]
            for mode in ('constant','amplitude','both','logscale'):
                a,s = [np.polyval(np.polyfit(depth[:size]-9,y[:size],degree),depth[idx]-9)[:,None]
                       for y,degree in zip(param.T,(int(mode!='constant'),int(mode in ('both','logscale'))))]
                if mode=='logscale':
                    s = np.exp(np.polyval(np.polyfit(depth[:size]-9,np.log(param[:size,1]),1),depth[idx]-9))[:,None]
                assert np.all(s>0) and np.all(a>0)
                r = M[cols]/s
                pred = a/(1+r) if metric==0 else a*np.exp(-np.sqrt(r))
                print('trend',kind,size,mode,round(rmse(pred.ravel(),target.ravel()),6))
    # Validation of completed utility at all 36 anchor cells and 30 withheld cells.
    for name,rows,cols in [('anchors',12,ANCHORS),('withheld',6,NEW)]:
        t = test[:rows,cols]
        H,P = [np.array([fit_shape(M[ANCHORS],y[ANCHORS,j],kind,True)[0][cols]
                         for y in train[:rows]]) for j,kind in [(0,'inverse'),(1,'sqrt')]]
        v = amp*np.exp(-decay*(depth[:rows,None]-4))
        for label,G in [('V',H*v),('k',H*k),('exposure',exposures[:rows] if name=='anchors' else None)]:
            if G is None:
                continue
            print(name,label,'G RMSE, N with B, N with B=0',np.round([
                rmse(G.ravel(),t[:,:,3].ravel()),rmse((G-P*A*B).ravel(),t[:,:,5].ravel()),
                rmse(G.ravel(),t[:,:,5].ravel())],5))
        print(name,'N zero RMSE',rmse(0,t[:,:,5].ravel()))
    deep = train[-1]
    result = dict(trends=trends,margins=M[NEW].tolist(),V=[amp,decay],k=k,A=A,B=B,depth=depth[-1])
    if "contract" in z:
        result["contract"] = json.loads(str(z["contract"]))
    original = z['x'][z['split']=='dev',5].mean(0)
    for j,kind in [(0,'inverse'),(1,'stretch')]:

        shallow,params = fit_shape(M,original[:,j],kind)
        frozen = deep[0,j]*shallow/shallow[0]
        refit,rparams = fit_shape(M[ANCHORS],deep[ANCHORS,j],kind,True)
        print(kind,'shallow,refit',params,rparams)
        result[kind] = dict(shallow=params.tolist(),transfer=frozen[NEW].tolist(),
                            refit_params=rparams.tolist(),refit=refit[NEW].tolist())
    H = np.array(result['inverse']['refit'])
    P = fit_shape(M[ANCHORS],deep[ANCHORS,1],'sqrt',True)[0][NEW]
    result['P_sqrt'] = P.tolist()
    result['gain_V'] = (H*amp*np.exp(-decay*(depth[-1]-4))-P*A*B).tolist()
    result['gain_k'] = (H*k-P*A*B).tolist()
    result['actual_50_minus_0_change'] = float(result['gain_V'][0]-
        (deep[0,0]*amp*np.exp(-decay*(depth[-1]-4))-deep[0,1]*A*B)-
        (train[5,1,7]-train[5,0,7]))
    result['gain_k_B0'] = (H*k).tolist()
    result['change_k_B0'] = float((H[0]-deep[0,0])*k-(train[5,1,7]-train[5,0,7]))
    print('shallow contrast',train[5,1,7]-train[5,0,7])
    print(json.dumps(result,indent=2,allow_nan=False))
    (folder/'predictions.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
