import json
import unittest
from types import SimpleNamespace

from cpe.plant import Halt
from cpe.studio import scaffold, runtime
from cpe.studio.lineage import Lineage


class SampleTests(unittest.TestCase):
    entry = dict(name="demo",tests=[dict(args=[[2,1]],expected=3),dict(args=[[1,2,3]],expected=6)])

    def test_no_imputed_credit(self):
        err = dict(checked=1,verdict="Fail",errors=["mutation"],failures=[[1,"mutation"]])
        self.assertFalse(scaffold.witnessed(self.entry,err))
        self.assertFalse(scaffold.witnessed(self.entry,dict(err,checked=2,failures=[])))
        self.assertEqual(scaffold.witnessed(self.entry,dict(err,checked=2)),[2])
        with self.assertRaises(Halt):
            scaffold.witnessed(self.entry,dict(err,failures=[[2,"out of range"]]))

    def test_tentative_pilot(self):
        def sample(xs):
            return scaffold.simplify(dict(request="question",files={}),self.entry,
                dict(verdict="Fail",checked=0,errors=["invalid"]),
                lambda *args: json.dumps(dict(issue="small",xs=xs,predict=6,why="conjecture")))
        for bad in ([2,1],["2"],[],[1,2,5]):
            self.assertIsNone(sample(bad))
        task = sample([3])
        for code,status in [("sum(xs)","repeatable"),("xs.pop()","unavailable")]:
            obs = scaffold.observe(self.entry,"def demo(xs):\n    return "+code,task)
            self.assertEqual(obs["status"],status)
            self.assertFalse(obs.get("agrees"))
        self.assertEqual(runtime.allocation("sustain"),runtime.allocation("roomier"))

    def test_lost_pass_even_if_prediction_matches(self):
        graph = Lineage()
        basis = graph.put("basis",dict(passed=[1],conjecture=dict(xs=[1],predict=1)),scope="cases")
        part = graph.put("part",dict(text="def demo(xs):\n    return 1"),[basis],scope="revision")
        check = graph.put("unit_test",dict(checked=2,verdict="Fail",failures=[[1,"error"]]),
                          [part],scope="public")
        cell = SimpleNamespace(tool=lambda role,need,*args:scaffold.observe(*args))
        ref = scaffold.select(cell,self.entry,graph,basis,part,check,lambda a,b,f,c:f(),True)
        review = graph.get(ref)["value"]
        self.assertTrue(review["after"]["agrees"])
        self.assertEqual(review["lost"],[1])
