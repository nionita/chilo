import unittest
import numpy as np
from site_sampling import shares, resample


class SamplingTest(unittest.TestCase):
    def test_strata(self):
        groups = np.array(['a','a','a','b'])
        np.testing.assert_equal(shares(groups,4),[3,1])
        np.testing.assert_equal(shares(groups,5),[4,1])
        y = np.array([1.,1.,1.,-3.])
        np.testing.assert_equal(resample(y,groups,4,50,123),np.zeros(50))

    def test_no_mass(self):
        self.assertTrue(np.isnan(resample(np.zeros(4),np.zeros(4),4,10,321)).all())

    def test_repeated_values(self):
        y = np.array([0.,0.,1.,-3.])
        b = resample(y,np.ones(4),1000,1000,42)
        self.assertAlmostEqual(b.mean(),-.5,places=2)
        self.assertTrue((abs(b)<=1).all())
