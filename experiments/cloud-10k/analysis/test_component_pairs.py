import unittest
from component_pairs import summarize


class PairsTest(unittest.TestCase):
    def test_direction_depth_margin(self):
        r = summarize([(6,0,'a','b',25),(6,1,'a','b',25),
                       (7,1,'a','b',25),(10,1,'b','a',-25)])
        self.assertEqual(r['raw'],[3,1,75,25])
        self.assertEqual(r['unique'],[1,1,25,25])
        self.assertEqual(r['unique25'],r['unique'])
        self.assertEqual(r['depth'],[2,1,50,25])
        self.assertEqual(r['margin'],[2,1,50,25])
        self.assertEqual(r['early1'],[1,0,25,0])
        self.assertEqual(r['late1'],[0,1,0,25])

    def test_inconsistent_label(self):
        with self.assertRaises(ValueError):
            summarize([(6,0,'a','b',1),(7,0,'a','b',2)])
