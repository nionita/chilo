import unittest
import numpy as np
from site_report import cuts, values


def key(iteration,ply,e,cut):
    result = iteration
    for radix,v in [(128,ply),(2,1),(6,e),(5,4),(3,2),(2,1),(2,1),(2,cut)]:
        result = result*radix+v
    return result


class SiteTest(unittest.TestCase):
    def test_histogram(self):
        lane = dict(counts=[[key(5,2,2,1),3],[key(5,2,3,0),4],[key(6,3,0,1),7]])
        a = cuts(lane,1)
        np.testing.assert_equal(a[5],[3,4,3])
        np.testing.assert_equal(a[6],[7,0,7])
        with self.assertRaises(ValueError):
            cuts(lane,2)

    def test_directions(self):
        scores = {'a':dict(cp=0,mate=None,nodes=1),'b':dict(cp=200,mate=None,nodes=1),
                  'c':dict(cp=None,mate=-1,nodes=1)}
        a,b,c = values(['a','a','b','c'],scores,12)
        self.assertEqual(a,0)
        self.assertLess(b,0)
        self.assertGreater(c,0)
        self.assertEqual(values(['x']*4,{},12),[0]*3)
