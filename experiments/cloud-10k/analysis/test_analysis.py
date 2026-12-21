from contextlib import redirect_stdout
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import chess
import numpy as np

import model
import pipeline as p


def sample():
    root = dict(id='test',fen=chess.STARTING_FEN,start_fen=chess.STARTING_FEN,
                history=[],phase='opening',split='dev')
    results = []
    for m in p.LANES:
        for b in p.CAPS:
            ns = [70000,125000,190000,260000]
            if m==0:
                ns.append(280000)
            t = [[n,'e2e4',2] for n in ns if n<b]
            changed = m==0 and b==200000
            results.append(dict(lane=m,budget=b,trace=t,nodes=b,lower_bound=changed,
                                decision=[len(t)+changed,'d2d4' if changed else 'e2e4',2],
                                cuts=[0]*5,depth_limit=False,interrupted=[len(t)+1,int(changed),'a2a3']))
    return root,dict(contract=p.CONTRACT,id=root['id'],results=results)


def seal(r):
    return p.encode(dict(r,checksum=p.sha(p.encode(r))))


class Tests(unittest.TestCase):
    def test_grid(self):
        root,r = sample()
        job = p.build(root,seal(r))
        self.assertEqual(len(job['pairs']),18)
        self.assertEqual(job['pairs'][3][2],1)
        self.assertEqual(job['pairs'][6][2],2)
        self.assertEqual(job['target'],5)
        self.assertEqual(p.needed(job,job['ref']),['d2d4','e2e4'])
        self.assertEqual(len(job['ties']),4)
        self.assertIsNone(job['pairs'][0][-1])
        self.assertEqual(job['pairs'][9][-1],'d2d4')

    def test_corruption(self):
        root,r = sample()
        with self.assertRaises(ValueError):
            p.build(root,seal(r).replace(b'test',b'fail'))
        r['results'][0]['trace'][0][2] = 77
        with self.assertRaises(ValueError):
            p.build(root,seal(r))
        r['results'][0] = r['results'][1]
        with self.assertRaises(ValueError):
            p.build(root,seal(r))

    def test_identity(self):
        root,r = sample()
        job = p.build(root,seal(r))
        job['pairs'][9] = [200000,0,2,'a','b',3,'c','d']
        ref = job['ref']+[[330000,'e2e4',2]]
        ref[2] = [190000,'v',1]
        scores = {u:[dict(cp=None,mate=z)]*2 for u,z in
                  zip('abcdv',[-1,1,-1,-1,1])}
        scores['e2e4'] = scores['a']
        data = dict(scores=scores,ref=ref)
        x = model.metrics(job,data,1)
        np.testing.assert_equal(x[3,0],[1,1,100,100,0,-100,-100])
        self.assertTrue(np.isnan(x[0,0,-1]))
        self.assertEqual(x[5,0,3],0)

    def test_models(self):
        x = np.zeros((8,6,3,7))
        x[...,0] = 2
        x[...,1] = 0.5
        x[...,2] = 3
        x[...,3] = 1
        x[...,5] = np.nan
        for i,j in enumerate(model.DIRECT):
            x[:,j,:,5] = np.log(p.CAPS[i]/200000)
        n,a = model.predict(x,'linear',True)
        np.testing.assert_allclose(n,2)
        np.testing.assert_allclose(a[:,:,0],np.tile(2+np.log(np.array(p.CAPS)/200000),(8,1)))
        for family in ['exp','inv']:
            self.assertEqual(model.predict(x,family,False)[1].shape,(8,3,3))
        samples = model.bootstrap(x,np.array(['a','b']*4),10)
        np.testing.assert_allclose(samples[:,3,0,0],2)

    def test_report(self):
        root,r = sample()
        job = p.build(root,seal(r))
        job['ties'] = []
        ref = job['ref']+[[330000,'e2e4',2]]
        scores = {u:[dict(cp=z,mate=None)]*2 for u,z in [('e2e4',10),('d2d4',20)]}
        data = dict(scores=scores,ref=ref)
        jobs = [dict(job,split=s,phase=a) for s in ('dev','val') for a in ('a','b')]
        stream = io.StringIO()
        with patch.object(model,'jobs',return_value=jobs), patch.object(model,'load',return_value=data), \
                patch.object(model,'EXPECTED',{'dev':2,'val':2}), redirect_stdout(stream):
            model.report(Path('.'),12)
        text = stream.getvalue()
        self.assertIn('exp log actual held-out RMSE MAE',text)
        self.assertNotIn('nan',text.lower())
        self.assertEqual(text.count('log minus constant RMSE'),6)

    def test_return_and_resume(self):
        root,r = sample()
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            out = base/'out'
            arc = base/'test.tgz'
            (base/'run').mkdir()
            (base/'manifest.json').write_bytes(b'test')
            with patch.object(p,'CONTRACT',p.sha(b'test')),patch.object(p,'package',return_value=({},[root])):
                r['contract'] = p.CONTRACT
                (base/'run/contract').write_text(p.CONTRACT)
                (base/'run/0000.json').write_bytes(seal(r))
                with tarfile.open(arc,'w:gz') as f:
                    for name in ['manifest.json','run/contract','run/0000.json']:
                        f.add(base/name,name)
                p.ingest(base,arc,p.sha(arc.read_bytes()),out)
                job, = p.jobs(out)
                path = out/'0000.json'
                obj = dict(ref=job['ref'],key=p.key(job),scores={k:[] for k in job['moves']})
                path.write_bytes(seal(obj))
                self.assertEqual(p.load(path,job),obj)
                path.write_bytes(path.read_bytes().replace(b'e2e4',b'e2e3'))
                with self.assertRaises(ValueError):
                    p.load(path,job)


if __name__=='__main__':
    unittest.main()
