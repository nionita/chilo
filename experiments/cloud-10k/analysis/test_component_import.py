import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from component_import import build, convert, M, ANCHORS


def sample():
    def lane(m):
        move = 'a2a3' if m=='off' else 'b2b3'
        return dict(lane=m,trace=[[i*1000,move,0] for i in range(1,13)],
                    decision=[12,'a2a3',0])
    return dict(net='a'*64,phase='opening',ref=['a2a3']*12,
                utility={'a2a3':52,'b2b3':49},
                shallow=list(map(lane,['off']+M.tolist())),
                deep=list(map(lane,['off']+M[ANCHORS].tolist())))


class ImportTest(unittest.TestCase):
    def test_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            data = ''.join(json.dumps(dict(sample(),id=s,split=s))+'\n'
                           for s in ('dev','val')).encode()
            (folder/'traces.jsonl').write_bytes(data)
            receipt = dict.fromkeys(('net','roots','profile','judge'),'a'*64)
            receipt['traces'] = hashlib.sha256(data).hexdigest()
            for net in ('b','a'):
                receipt['net'] = net*64
                (folder/'contract.json').write_text(json.dumps(receipt))
                if net=='b':
                    with self.assertRaises(ValueError):
                        build(folder)
                else:
                    build(folder)
            with np.load(folder/'panel.npz') as z:
                np.testing.assert_equal(z['x'][0,-1,0],[0,1,3,0,3,-3,12,0,3])
                self.assertTrue(np.isnan(z['x'][0,-1,1]).all())
                self.assertEqual(json.loads(str(z['contract'])),receipt)

    def test_prefix(self):
        row = sample()
        row['deep'][1]['trace'][0][1] = 'a2a3'
        with self.assertRaises(ValueError):
            convert(row)
