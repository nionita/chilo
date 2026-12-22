import unittest
import numpy as np
from component_eval import design, predict


class RootFeatures(unittest.TestCase):
    def test_balance_is_symmetric_and_lane_specific(self):
        n = np.array([16,16,16])
        e = np.array([300,0,-300])
        h = np.array([8,9,10])
        early = np.array([0,300,-300])
        x = design('nhqr',n,e,h,early)
        np.testing.assert_equal(x[:,2],[-1,0,1])
        np.testing.assert_equal(x[:,3],[.5,1,.5])
        np.testing.assert_equal(x[:,4],[1,.5,.5])

    def test_piece_baseline_and_bounds(self):
        n = np.array([2,16,32])
        np.testing.assert_equal(predict('n',[50,5],n,n,n,n),[0,50,100])
