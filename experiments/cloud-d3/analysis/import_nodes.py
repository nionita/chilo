from engine import *
import tarfile
p=Path('../cloud-packages/chilo-d3-nodes-20261220')
arc='chilo-d3-nodes-20261220-results.tgz'
assert sha(arc)=='48788a2ddc12a6e19fdc4fc565de3fbff67d55b20c6d2192cdd0865c5b94c870'
contract=sha(p/'manifest.json')
manifest=json.load(open(p/'manifest.json'))
for k in ('roots.json','weights.bin','probe'):assert sha(k)==(manifest['files']|manifest['inputs'])[k]
roots=json.load(open('roots.json'))
with tarfile.open(arc) as tar:
    entries={f.name:tar.extractfile(f).read() for f in tar if f.isfile()}
    assert len(entries)==len(tar.getmembers())==38402
    assert entries.pop('manifest.json')==(p/'manifest.json').read_bytes() and entries.pop('run/contract').decode()==contract
out=Path('rows');out.mkdir(exist_ok=True)
joint=Path('../futility-joint-20261220')
count=ext=cap=0
for i,r in enumerate(roots):
    f=f'{i:04}.json'
    old=json.load(open(f"../futility-d2-17-20261219/{r['split']}/{r['index']:05}.json"))
    lab=json.load(open(Path('../futility-d3-20261220/labels')/f))
    assert old['id']==r['id']==lab['id']
    scores=lab['scores']
    for k in ('extra','utility_scores'):
        if (joint/k/f).exists():scores.update(json.load(open(joint/k/f)))
    budgets={};need=set();limits=[]
    for b in manifest['budgets']:
        traces={}
        for lane in manifest['lanes']:
            a=json.loads(entries.pop(f'run/{i:04}-{lane}-{b}.json'))
            h=a.pop('checksum')
            assert hashlib.sha256(json.dumps(a,separators=(',',':'),sort_keys=True).encode()).hexdigest()==h
            assert (a['id'],a['contract'],a['lane'],a['budget'])==(r['id'],contract,lane,b)
            t=a['trace']
            assert 0<len(t)<=64 and t[-1][0]<=a['nodes']<=b
            if len(t)==64:
                assert a['depth_limit'] and t[-1][0]==a['nodes']
                limits.append([b,lane]);cap+=1
            else:assert a['nodes']==b
            if lane=='off':assert [len(t),*t[-1]]==old['fixed'][str(b)]['300'],(i,b,t[-1])
            traces[str(lane)]=t
        budgets[str(b)]=traces
        moves={t[-1][1] for t in traces.values()}
        if len(moves)>1:need.update(moves)
    for k,t in budgets['1000000'].items():
        for ts in budgets.values():assert t[:len(ts[k])]==ts[k]
    target=max(map(len,budgets['1000000'].values()))
    ext+=target>len(budgets['1000000']['off'])
    count+=len(need-scores.keys())
    save(out/f,dict(id=r['id'],split=r['split'],ply=lab['ply'],scores=scores,budgets=budgets,limits=limits,target=target,missing=sorted(need-scores.keys())))
assert not entries
print('depth limits, missing moves, extensions',cap,count,ext)
