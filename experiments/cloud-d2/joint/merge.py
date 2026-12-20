from engine import *
import tarfile
p=Path('../cloud-packages/chilo-d2-depth-20261220')
d=Path('../futility-d3-20261220')
n=Path('../futility-noise-20261220')
archive='chilo-d2-depth-20261220-results.tgz'
assert sha(archive)=='19efe346fd175b506099ddcd0b0e26a91d926b77b03c654c2ac5aa8f7b3a99fd'
contract=sha(p/'manifest.json')
for k,h in json.load(open(p/'manifest.json'))['files'].items():assert sha(p/k)==h
assert sha('roots.json')==sha(p/'roots.json')==sha(n/'roots.json')==sha(d/'roots.json')
roots=json.load(open('roots.json'))
with tarfile.open(archive) as tar:
    entries={f.name:tar.extractfile(f).read() for f in tar if f.isfile()}
    assert len(entries)==len(tar.getmembers())==6464
    assert entries.pop('manifest.json')==(p/'manifest.json').read_bytes()
    assert entries.pop('run/contract').decode()==contract
margins=sorted(int(f.name) for f in (d/'records').iterdir() if len(list(f.glob('*.json')))==3200)
print('complete margins',margins)
assert len(margins)==17
todo=[]
Path('joined').mkdir(exist_ok=True)
Path('extra').mkdir(exist_ok=True)
for i,r in enumerate(roots):
    f=f'{i:04}.json'
    base=json.load(open(n/'records'/f))
    lab=json.load(open(d/'labels'/f))
    assert base['id']==lab['id']==r['id'] and base['ply']==lab['ply']
    traces=base['traces']
    for k in r['lanes']:
        a=json.loads(entries.pop(f'run/{i:04}-{k}.json'))
        h=a.pop('checksum')
        assert hashlib.sha256(json.dumps(a,separators=(',',':'),sort_keys=True).encode()).hexdigest()==h
        assert (a['id'],a['contract'],a['lane'])==(r['id'],contract,k)
        assert len(a['trace'])==10 or a['nodes']==100000000
        tr={str(j+1):v for j,v in enumerate(a['trace'])}
        if not k:assert traces['0']==tr
        else:traces[str(k)]=tr
    for m in margins:
        t=json.load(open(d/'records'/str(m)/f))
        assert t['id']==r['id'] and t['margin']==m
        traces['d3-'+str(m)]=t['trace']
    moves=set()
    for depth in ('9','10'):
        options={t[depth][1] for t in traces.values() if depth in t}
        if len(options)>1:moves.update(options)
    scores={u:lab['scores'][u] for u in moves if u in lab['scores']}
    missing=sorted(moves-scores.keys())
    if missing:todo.append((i,missing))
    save(Path('joined')/f,dict(id=r['id'],split=r['split'],ply=lab['ply'],scores=scores,traces=traces))
assert not entries
print('missing',len(todo),'roots',sum(len(m) for _,m in todo),'moves',flush=True)
save(Path('todo.json'),todo)
