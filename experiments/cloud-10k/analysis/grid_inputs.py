"""Freeze the old 320k traces and already graded moves without modifying either run."""
import json
from pathlib import Path
import tarfile
import sys
import adjacent
from pipeline import encode, jobs, load, package, require, sha, verified, SF, ENGINE, CONTRACT

ARCHIVE = 'b7da07ede4ebe90750266ae0698489e178c17dc818b274a2b36418f8e80256e9'
ADJ = '54178afb1862ab8ba82e61b3235b87d6c64da99e8e7fea4444a257881dcfbb77'


def prepare(out):
    base = out.parent
    old = base/'fp-10k-analysis-20261221'
    adj = base/'fp-adjacent-20261221'
    pkg = base/'cloud-packages/chilo-fp-10k-20261221'
    cfg,roots = package(pkg)
    verified(out/'runner/run.py',cfg['files']['run.py'])
    manifest = json.loads(verified(adj/'manifest.json',ADJ))
    path = Path.home()/'Tune/futility/cloud-10k/chilo-fp-10k-20261221-results.tgz'
    verified(path,ARCHIVE)
    count = missing = 0
    with tarfile.open(path,'r|gz') as f, (out/'inputs.jsonl').open('xb') as stream:
        require(sha(f.extractfile(f.next()).read())==CONTRACT,'manifest')
        require(f.extractfile(f.next()).read()==CONTRACT.encode(),'contract')
        for i,(job,r,e) in enumerate(zip(jobs(old),roots,manifest,strict=True)):
            name = f'{i:04d}.json'
            item = f.next()
            require(item.name=='run/'+name,name)
            data = json.load(f.extractfile(item))
            checksum = data.pop('checksum')
            require(sha(encode(data))==checksum==job['source'] and
                    data['id']==job['id']==r['id']==e['id'],name)
            lanes = [q for q in data['results'] if q['budget']==320000]
            require([q['lane'] for q in lanes]==['off',0,174,750],name)
            row = load(old/name,job)
            require(sha(encode(row))==e['source'],name)
            scores = row['scores']
            if e['moves']:
                scores.update(adjacent.read(adj/name,sha(encode(e)),e['moves']))
            adjacent.check(scores,scores.keys())
            count += len(scores)
            need = set()
            for q in lanes[1:]:
                for a,b in zip(lanes[0]['trace'][3:12],q['trace'][3:12]):
                    if a[1]!=b[1]:
                        need.update([a[1],b[1]])
            missing += len(need-scores.keys())
            stream.write(encode(dict(root=r,lanes=lanes,ref=row['ref'],known=sorted(scores)))+b'\n')
    require((count,missing)==(13861,231),(count,missing))
    receipt = dict(archive=ARCHIVE,adjacent=ADJ,package=CONTRACT,known=count,missing=missing,
                   judge=SF,helper=ENGINE,inputs=sha((out/'inputs.jsonl').read_bytes()))
    (out/'receipt').write_bytes(encode(receipt))
    print(receipt)


if __name__=='__main__':
    prepare(Path(sys.argv[1]))
