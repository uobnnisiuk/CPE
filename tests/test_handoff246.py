import unittest

import test_e107 as lab
from test_shape207 import draft
from test_construct import events
from cpe.plant import Halt
from cpe.studio import shape,runtime


def order():
    tests = ([],[7,8,9],[1,2,3,4,5,6])
    def entry(name,index):
        return dict(name=name,purpose=name,tests=[
            dict(args=[v],expected=v[index::3]) for v in tests])
    return dict(kind="library",linkage="dag/1",request="Report the first and last fields.",
                files={"format.md":"Three fields per item."},
                api=[entry("first",0),entry("last",2)])


BODY = """def first(xs):
    return [a for a,b,c in xs]

def last(xs):
    out = []
    for i in range(len(xs)):
        x,y,z = xs[i][0],xs[i][1],xs[i][2]
        out.append(z)
    return out
"""
ADAPTER = "    return [xs[i:i+3] for i in range(0,len(xs),3)]"
DIRECT = "def first(xs): return xs[::3]\ndef last(xs): return xs[2::3]"


class Preparation(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_scope_and_integration(self):
        for b in "ab":
            mode = "basehandoff"+b
            self.assertEqual(runtime.allocation(mode),runtime.allocation("basereclaim"+b))
            d,s = self.produce(mode,[BODY,ADAPTER],order())
            self.assertEqual((s["calls"],s["status"]),(2,"Review"))
            proof, = events(d,"handoff")
            self.assertEqual((proof["active"],proof["slot"],proof["instead"]),(1,2,"first"))
            self.assertEqual(proof["evidence"]["fields"],3)
            self.assertIn("for (a, b, c) in xs",self.messages[1])
            self.assertNotIn("out.append",self.messages[1])
            self.assertEqual(d["current"].split("\n\n",1)[1].replace("    xs = part_1(xs)\n",""),BODY)
            self.assertEqual(d["attempts"][1]["plan"]["route"],"handoff")
            self.assertEqual(d["attempts"][0]["trace"]["passed"],[1,4])

    def test_same_shape_wrong_meaning_protect_and_resume(self):
        first = "def first(xs): return xs[::3]"
        last = "def last(xs): return xs[2::3]"
        for invalid in [ADAPTER.replace("i+3]","i+3][::-1]"),"    return xs",
                        ADAPTER+"\n\ndef other(xs): return xs"]:
            d,s = self.produce("basehandoffa",[BODY,invalid,first,last],order())
            self.assertEqual((s["status"],s["calls"]),("Review",4))
            self.assertEqual(len(events(d,"handoff")),1)
            self.assertNotIn("part_1",d["current"])
            if d["attempts"][1]["plan"]["route"]=="handoff":
                self.assertEqual(d["attempts"][1]["selected"],1)

    def test_scope_rejects_new_defs_and_calls_before_assembly(self):
        o = order()
        d = draft(BODY,o)
        for bad in ("def part_1(xs,x): return x", "    return first(xs)", "    import os",
                    "    return xs\ndef extra(xs): return xs", "    return part_1(xs)"):
            with self.assertRaises(Halt):
                shape.attach(o,d,bad)
        self.assertEqual(shape.attach(o,d,ADAPTER),shape.attach(o,d,shape.HEADER+ADAPTER))

    def test_no_common_evidence(self):
        o = order()
        for text in [DIRECT, BODY.replace("a,b,c","a,b"), BODY.replace("    out = []","    xs = xs[:]\n    out = []"),
                     BODY.replace("x,y,z = xs[i][0],xs[i][1],xs[i][2]","z = xs[i]"),
                     BODY.replace("return [a for a,b,c in xs]","return last(xs)"),
                     BODY+"\ndef part_1(xs): return xs"]:
            obj = draft(text,o)
            self.assertIsNone(shape.handoff(o,obj))
        obj = draft(BODY,o)
        obj["units"]["last"] += "# stale"
        self.assertIsNone(shape.handoff(o,obj))
        obj = draft(BODY,o)
        obj["trace"]["conditions"][1]["result"] = "passed"
        self.assertIsNone(shape.handoff(o,obj))

    def test_success_and_unnecessary_helper_recovery(self):
        for source in (DIRECT,DIRECT+"\ndef part_1(xs): return xs"):
            d,s = self.produce("basehandoffb",[source],order())
            self.assertEqual((s["status"],s["calls"]),("Review",1))
            self.assertFalse(events(d,"handoff"))
