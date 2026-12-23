import unittest
from grid_return import need, traces
from grid_finish import actual


class DeepGridTest(unittest.TestCase):
    def test_exact_cap(self):
        lanes = [dict(trace=[[300,'e2e4',1],[400000,'d2d4',2]])]
        self.assertEqual(len(traces(lanes,400000)[0]),1)
        self.assertEqual(len(traces(lanes,1280000)[0]),2)

    def test_missing_after_extension(self):
        job = dict(actual=[['a','a'],['b','c']],scores={'c':{}},
                   lanes=[dict(trace=[[100,'a',1]]),dict(trace=[[100,'a',1],[300,'a',1]])])
        self.assertEqual(actual(job),['b'])
        ref = [[100,'a',1]]
        self.assertEqual(need(job,ref),['b'])
        self.assertEqual(need(job,ref+[[500,'d',2]]),['a','b','d'])

    def test_no_grade_for_identical_decisions(self):
        job = dict(actual=[['a','a'],['b','b']],scores={})
        self.assertEqual(actual(job),[])
