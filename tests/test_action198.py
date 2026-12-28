import unittest
from cpe.studio import lab_worker
from cross_action198 import action, predicate


class Action(unittest.TestCase):
    def test_restricted(self):
        order = dict(fields=["small","large"])
        for expr in ("","True #", "False\n    return True","False; pass","a:=2"):
            self.assertIsNone(predicate(order,expr))
        for expr in ("missing","float.__dict__"):
            self.assertFalse(lab_worker.run(predicate(order,expr),"probe",[1,2])["ok"])
        source = predicate(order,"small < large")
        for x in (1,2,3):
            self.assertIs(lab_worker.run(source,"probe",[x,2])["value"],x<2)

    def test_do_not_demand_nothing(self):
        fields = dict(first={},extra={})
        msg = dict(schema=dict(properties=fields))
        case = dict(action="review",flags=["first"])
        for bad in ('{"first":false,"extra":""}','{"first":1,"extra":"x"}','{}'):
            self.assertIsNone(action({},case,msg,bad))
        self.assertEqual(action({},case,msg,'{"first":false,"extra":"x"}'),dict(kept=[],extra="x"))
