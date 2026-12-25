import unittest
from cpe.plant import Halt
from study_retention import transition


class RetentionTest(unittest.TestCase):
    def test_only_observed_failure_is_regression(self):
        metrics = transition({0,1,2},({1,3},{2,5}),6)
        self.assertEqual(metrics,dict(passed=2,failed=2,unknown=2,new_pass=1,
                         preserved=1,regressed=1,no_longer_observed=1))
        with self.assertRaises(Halt):
            transition({0},({0},{0}),2)
