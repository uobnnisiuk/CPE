import unittest
from unittest.mock import patch

from cpe.studio import branching, instruments, shape, workshop


ORDER = dict(kind="library", linkage="dag/1", request="Report total and double.",
             files={"spec.md":"Use all input integers."},
             api=[dict(name=name, purpose=name, tests=[dict(args=[[2,-1]], expected=n),
                                                        dict(args=[[]], expected=0)])
                  for name,n in (("total",1), ("twice",2))])
PROVIDER = "def total(xs): return sum(xs)\n\n"
BODY = "def twice(xs):\n    return 2 * total([xs])\n"


def draft(text, order=ORDER):
    check = instruments.incident(order, text)
    trace = branching.trace(order, check)
    return dict(text=text, screen=check, trace=trace, units=branching.files(text, trace["calls"]))


class Shape(unittest.TestCase):
    def test_preserve_source_and_recheck(self):
        for item in ("xs", "xs[:]", "xs[0:len(xs):1]", "\n        xs[:i+1]\n    "):
            body = ("def twice(xs):\n    label='計'; i=len(xs); return 2 * total(["
                    +item+"])   # [xs]\n")
            d = draft(PROVIDER+body)
            action, edited = shape.flatten(ORDER,d)
            self.assertEqual(action, dict(target="twice",provider="total",line=4))
            self.assertEqual(edited, body.replace("(["+item+"])","("+item+")"))
            after = draft(workshop.combine(d,action["target"],edited))
            self.assertEqual(after["screen"]["verdict"], "Pass")
            self.assertEqual(after["units"]["total"], d["units"]["total"])
            self.assertIsNone(shape.flatten(ORDER,after))

    def test_upstream_can_still_be_wrong(self):
        d = draft(PROVIDER.replace("sum(xs)","sum(xs)+1")+BODY)
        action, edited = shape.flatten(ORDER,d)
        after = draft(workshop.combine(d,action["target"],edited))
        self.assertEqual(after["screen"]["verdict"],"Fail")
        self.assertTrue(all("raised=" not in r["result"] for r in after["trace"]["conditions"]))

    def test_structure_and_binding(self):
        for change in ("xs=[xs]\n    return 2 * total([xs])",
                       "if False: xs[0] = 1\n    return 2 * total([xs])",
                       "if False: xs.clear()\n    return 2 * total([xs])",
                       "return total([xs]) + total([xs[:]])",
                       "return total([xs,])", "return total([[xs]])",
                       "return total([xs[0]]) + 1 + []",
                       "x = xs\n    return total([x])",
                       "return total([xs for xs in [xs]])",
                       "return total([xs]) + sum(map(lambda xs: xs, []))"):
            with self.subTest(change=change):
                d = draft(PROVIDER+"def twice(xs):\n    "+change+"\n")
                self.assertTrue(any(r["result"].endswith(" raised=TypeError")
                                    for r in d["trace"]["conditions"]))
                self.assertIsNone(shape.flatten(ORDER,d))

    def test_only_public_integer_inputs_and_observed_errors(self):
        for xs in (["a"], []):
            changed = dict(ORDER["api"][0], tests=[dict(args=[xs],expected=0)])
            order = dict(ORDER,api=[changed, ORDER["api"][1]])
            self.assertIsNone(shape.flatten(order,draft(PROVIDER+BODY,order)))
        text = PROVIDER.replace("sum(xs)","len(xs)")+BODY
        self.assertIsNone(shape.flatten(ORDER,draft(text)))
        invalid = draft(PROVIDER+BODY.replace("return","import os; return"))
        missing = draft(PROVIDER+BODY)
        missing["units"]["twice"] = "not verified"
        with patch.object(shape.ast,"parse",side_effect=AssertionError):
            self.assertIsNone(shape.flatten(ORDER,invalid))
            self.assertIsNone(shape.flatten(ORDER,missing))

    def test_helpers_have_no_public_input_contract(self):
        text = (PROVIDER+"def part_1(xs): return sum(xs)\n"+
                BODY.replace("total","part_1"))
        d = draft(text)
        self.assertTrue(d["units"])
        self.assertIsNone(shape.flatten(ORDER,d))

    def test_partial_run_is_not_evidence(self):
        text = BODY+"\ndef total(xs):\n    if xs: xs.append(1)\n    return sum(xs)\n"
        d = draft(text)
        self.assertIn("unobserved",[r["result"] for r in d["trace"]["conditions"]])
        self.assertIsNone(shape.flatten(ORDER,d))
