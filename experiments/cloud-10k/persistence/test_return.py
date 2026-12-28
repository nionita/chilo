import unittest
import numpy as np
from report import compare
from grade import need


class ReturnTest(unittest.TestCase):
    def test_interaction(self):
        # C-D minus A-B, with a different value in the second budget
        x=np.array([[[5,4,0,3,3,1,2],[5,4,4,2,4,3,2]]])
        self.assertEqual(compare(x).tolist(),[[[1,-3,2,-1,-4,5,-5,3],[1,2,1,-2,1,-1,-1,0]]])

    def test_grading(self):
        job=dict(last=[[[1,'x'],[2,'x']],[[1,'x'],[1,'z']]],scores={'x':{}})
        self.assertEqual(need(job,[[0,'x']]),['z'])
        self.assertEqual(need(job,[[0,'x'],[0,'y']]),['y','z'])
