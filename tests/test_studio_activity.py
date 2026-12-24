import unittest
from unittest.mock import patch

from cpe.studio import activity


class BranchActivity(unittest.TestCase):
    source = """def check(xs):
    out = []
    for x in xs:
        if x > 1:
            out.append(x)
    return out
"""
    order = dict(kind="maintenance", files={"module.py":source},
                 examples=[dict(args=[[1,3]],expected=[1,3]),dict(args=[[2]],expected=[2])])

    def test_instrumentation(self):
        result = activity.measure(self.order, self.source)
        self.assertEqual(result["executions"],4)
        self.assertEqual([r["counts"] for r in result["observations"]], [[2,1,1],[1,1,0]])
        self.assertIn("L4 x > 1 false: [1, 0]",activity.handoff(result))
        self.assertNotIn("out.append", activity.handoff(result))

    def test_admission(self):
        for src in ("123","def",self.source.replace("out", "branch_counts"),
                    self.source.replace("return out", "xs.clear()\n    return out"),
                    self.source.replace("x > 1","x >= 1")):
            self.assertEqual(activity.measure(self.order,src)["status"],"unavailable")

    def test_disagreement(self):
        a = ([{"value":[3]}, {"value":[2]}], None)
        b = ([{"value":[[4],[2,1,1]]}, {"value":[[2],[1,1,0]]}],None)
        with patch.object(activity.differential, "_observe", side_effect=[a,b,a,b]):
            self.assertEqual(activity.measure(self.order,self.source)["status"],"unavailable")

    def test_trigger(self):
        row = dict(screen=dict(verdict="Fail",failures=[[1,"expected=1 actual=2"]]))
        self.assertTrue(activity.stalled([row,row]))
        self.assertFalse(activity.stalled([row]))
        self.assertFalse(activity.stalled([row,dict(screen={"verdict":"Pass"})]))
        row["screen"]["failures"][0][1] = "raised ValueError"
        self.assertFalse(activity.stalled([row,row]))
