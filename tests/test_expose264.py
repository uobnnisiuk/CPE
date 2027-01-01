"""Scope proofs, original refusal, and four-way checks without release authority."""
import ast
import unittest
import test_e107 as lab
from test_construct import events
from cpe.studio import binding,interventions,runtime
from study_expose264 import screen

LIFT = """def size(xs):
    def count(t):
        return len(t)
    return count(xs)
def twice(xs):
    return 2*size(xs)"""
DELETE = """def size(xs):
    table = {}
    for k in xs:
        table[k] = 0
        if k in table:
            v = table[k]
            del table[k]
    return len(xs)
def twice(xs):
    return 0"""


def attempt(text,kind):
    return binding.expose(lab.ORDER,dict(text=text,screen=dict(verdict="Fail",
                          checked=0,errors=["ValueError forbidden "+kind])))


class Exposure(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_helper_does_not_capture(self):
        for alt in ("len(xs)", "count(t)", "sum(map(lambda t: len(t), t))","__x(t)"):
            self.assertIsNone(attempt(LIFT.replace("len(t)",alt),"FunctionDef"))
        for alt in ("x = count; return x(xs)","count = 0; return count(xs)",
                    "return (lambda count: count(xs))(sum)"):
            self.assertIsNone(attempt(LIFT.replace("return count(xs)",alt),"FunctionDef"))
        self.assertIsNone(attempt(LIFT,"Delete"))
        data,r = self.produce("baseobservea",[LIFT])
        d,f = data["attempts"]
        self.assertEqual(d["screen"]["errors"],["ValueError forbidden FunctionDef"])
        self.assertEqual((f["plan"]["route"],f["selected"],r["calls"],r["status"]),
                         ("exposure",2,1,"Review"))
        self.assertIn("part_1",f["units"])

    def test_reject_unknown_operation_or_binding(self):
        for a,b in (("table = {}","table = xs"),("table = {}","table = {}; alias = table"),
                    ("v = table[k]","k = 0"),("v = table[k]","v = table.pop(k)"),
                    ("k in table","k not in table"),("del table[k]","del table[v]"),
                    ("v = table[k]","table = {}"),("v = table[k]","v = eval('0')")):
            self.assertIsNone(attempt(DELETE.replace(a,b),"Delete"))
        edit,body = attempt(DELETE,"Delete")
        self.assertIn("table.pop(k)",body)
        self.assertEqual(edit["evidence"][0]["key"],"k")
        self.assertFalse(any(isinstance(n,ast.Delete) for n in ast.walk(ast.parse(body))))

    def test_held_and_observed_are_distinct(self):
        self.assertEqual(runtime.allocation("baseobservea"),runtime.allocation("basepairworka"))
        other = "def size(xs): return 0\ndef twice(xs): return 2*len(xs)"
        data,r = self.produce("baseobserveb",[DELETE,other])
        self.assertEqual(self.messages[1],binding.notice("Delete")+self.messages[0])
        self.assertEqual([d["plan"]["route"] for d in data["attempts"]],
                         ["direct","exposure","isolateunit","reuse"])
        self.assertEqual(data["attempts"][1]["selected"],1)
        self.assertEqual(events(data,"opportunity")[0]["supported"],[2])
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))

    def test_original_recovery_and_direct_success(self):
        for source in (lab.GOOD,lab.GOOD+"\ndef part_1(xs): return 0"):
            data,r = self.produce("baseobservea",[source])
            self.assertEqual((r["calls"],r["status"]),(1,"Review"))
            self.assertFalse(events(data,"exposure"))

    def test_dependency_and_common_failure_required(self):
        a = dict(screen(lab.ORDER,lab.BAD),number=1)
        other = "def size(xs): return len(xs)+1\ndef twice(xs): return 2*size(xs)"
        b = dict(screen(lab.ORDER,other),number=2)
        meta,texts = interventions.coupled(lab.ORDER,[a,b])
        self.assertEqual(meta["failures"],[2])
        self.assertEqual([screen(lab.ORDER,t)["screen"]["verdict"] for t in texts],
                         ["Fail","Pass"])
        self.assertIsNone(interventions.coupled(lab.ORDER,[a,a]))
        for src in (other.replace("2*size(xs)","len(xs)"),lab.GOOD):
            self.assertIsNone(interventions.coupled(lab.ORDER,[a,dict(screen(lab.ORDER,src),number=2)]))

    def test_rejected_observation_and_revision_form_one_experiment(self):
        initial = DELETE.replace("return 0","return size(xs)")
        other = "def size(xs): return len(xs)+1\ndef twice(xs): return 2*size(xs)"
        data,r = self.produce("baseobservea",[initial,other])
        record, = events(data,"crossing")
        self.assertEqual((record["first"],record["second"],record["reserved"]),(2,3,3))
        self.assertEqual(len(record["checks"]),2)
        last = data["attempts"][-1]
        self.assertEqual(last["plan"]["route"],"crossed")
        self.assertEqual(last["screen"],record["checks"][1]["screen"])
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))
