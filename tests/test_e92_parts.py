"""Synthetic control cases. No delivery is inferred from these tests."""
import json
from types import SimpleNamespace
import unittest

from cpe.plant import Halt, version
from cpe.studio import dependencies, instruments, library
from cpe.studio.lineage import Lineage
from cpe.studio.runtime import allocation


class PartTests(unittest.TestCase):
    def setUp(self):
        self.names = ["left","right","other"]
        self.order = dict(kind="library",request="Probe",files={"spec.md":"Text."},
                          api=[dict(name=n,purpose="Return input length.",
                                    tests=[dict(args=[[1]],expected=1)]) for n in self.names])
        self.idea = dict(rule="A tentative policy",sources=["spec.md"],applies=self.names[:2],
                         predict=dict(left=2,right=1,other=3))

    def test_shape_and_scope(self):
        self.assertEqual(dependencies.conflicts(self.order,self.idea),["left"])
        self.assertIsNone(dependencies.propose(self.order,lambda *a:"{}"))
        self.assertFalse(dependencies.compatible(True,dependencies.shape(1)))
        self.assertEqual(dependencies.shape([]),dependencies.shape(["a"]))
        self.assertIsNone(dependencies.propose(self.order,lambda *a:
                          json.dumps(dict(self.idea,sources=["fake"]))))

    def test_public_contract(self):
        self.assertIs(instruments.validate(self.order),self.order)
        for name in ["__name__", "xs", "sum", "return","other"]:
            self.order["api"][0]["name"] = name
            with self.assertRaises(Halt):
                instruments.validate(self.order)

    def test_scope_must_match_lineage(self):
        g = Lineage()
        root = g.put("order",version(self.order),scope="test")
        h = dependencies.register(g,root,self.order,self.idea)
        p = g.put("part","body",[h],scope="test")
        with self.assertRaises(Halt):
            dependencies.retire(g,root,self.order,h,{"left":p})
        self.assertFalse(g.withdrawals)

    def test_controlled_retraction(self):
        calls = []
        cell = SimpleNamespace(log=SimpleNamespace(send=lambda *a,**kw: None),mode="retire",
                               times=[],inference_limits=allocation("retire"),totals=dict(
                               calls=0,tools=0,input_tokens=0,output_tokens=0,reused=0,repairs=0))
        cell.tool = lambda role,need,entries,source:library.diagnose(entries,source)
        def infer(node,role,msg,limit):
            cell.totals["calls"] += 1
            calls.append(msg["text"])
            if node=="forecast":
                self.assertNotIn('"expected"',msg["text"])
                return json.dumps(self.idea)
            if node=="rederive":
                self.assertNotIn(self.idea["rule"],msg["text"])
                return json.dumps(dict(rule="Revised",sources=["spec.md"],applies=self.names[:2]))
            name = next(n for n in self.names if '"name":"'+n+'"' in msg["text"])
            return f"def {name}(xs):\n    return len(xs)"
        d = library.run(cell,self.order,infer,lambda a,b,fn,c:fn(),
                        lambda s:instruments.incident(self.order,s))
        first,second = d["attempts"]
        graph = Lineage(**d["trial_graph"])
        self.assertEqual(first["screen"]["verdict"],"Pass")
        self.assertEqual(first["dispute"],["left"])
        self.assertEqual(second["made"],self.names[:2])
        self.assertNotIn(self.idea["rule"],calls[3])
        self.assertEqual(first["parts"]["other"],second["parts"]["other"])
        self.assertEqual(len(cell.times),2)
        with self.assertRaises(Halt):
            graph.get(first["decision"])
        graph.get(second["decision"])
        self.assertEqual(d["terminal"],"submit")
