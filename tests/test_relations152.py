import json
import unittest
import test_e107 as lab
from test_construct import events
from test_design import ORDER, RIGHT, WRONG
from test_refine import NOTES, EXACT
from test_finite import AXES
from cpe.studio.construct import splice
from cpe.studio.factors import join
from cpe.studio.finite import sweep


GROUPS = '{"groups":["a target","link"]}'
A = '    return xs[0]==4'
B = '    return xs[1]==xs[0]'


class Relations(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def run_parts(self,*codes):
        return self.produce("factor",[WRONG,NOTES,AXES,GROUPS,*codes],ORDER)

    def test_conjunction(self):
        d,r = self.run_parts(A,B)
        self.assertEqual((json.loads(d["current"]),r["calls"]),(json.loads(RIGHT),6))
        self.assertEqual(len(events(d,"sweep")),3)
        self.assertEqual(len(events(d,"point")),2)

    def test_correct_one_and_keep_other(self):
        for bad in ("    pass","    return False","    return 1","    return xs[9]",
                    "    return True\ndef rogue(xs): return True"):
            d,r = self.run_parts(A,bad,B)
            self.assertEqual(json.loads(d["current"]),json.loads(RIGHT))
            self.assertEqual(r["calls"],7)
            self.assertEqual(len([v for v in events(d,"relation-unit") if v["index"]==0]),1)

    def test_joint_conflict(self):
        d,r = self.run_parts(A,"    return xs[0]==3",'{"target":"r1","reason":"wrong variable"}',B)
        self.assertEqual((r["calls"],len(events(d,"sweep"))),(8,5))
        self.assertEqual(json.loads(d["current"]),json.loads(RIGHT))

    def test_retract_joint(self):
        d,r = self.run_parts(A,"    return xs[0]==3",'{"target":"reset","reason":"reset"}',EXACT)
        self.assertTrue(events(d,"formulation"))
        self.assertEqual(json.loads(d["current"]),json.loads(RIGHT))

    def test_fallback(self):
        d,r = self.produce("factor",[WRONG,NOTES,AXES,'{"groups":[]}',EXACT],ORDER)
        self.assertTrue(events(d,"formulation"))

    def test_blind_and_given(self):
        d,r = self.produce("factor",[RIGHT,NOTES.replace("solve","given")],ORDER)
        self.assertEqual(r["calls"],2)
        self.assertFalse(events(d,"predicate"))

    def test_isolated_relation_contract(self):
        for code in ("return None","return 1","xs.append(3); return True","return relation0(xs)"):
            self.assertFalse(sweep(join({0:"def relation0(xs): "+code}),[[2,3]])["ok"])


class Editing(unittest.TestCase):
    produce = lab.LabIntegration.produce
    order = dict(lab.ORDER,api=[lab.ORDER["api"][0],dict(lab.ORDER["api"][1],
                  tests=[*lab.ORDER["api"][1]["tests"],dict(args=[[]],expected=0)])])
    wrong = "def size(xs): return len(xs)\ndef twice(xs):\n    n = size(xs)\n    return n"
    edit = dict(first=3,last=3,replacement="return 2*n")

    def test_persist(self):
        d,r = self.produce("keepunit",[self.wrong,json.dumps(self.edit)],self.order)
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))
        self.assertEqual(d["attempts"][0]["sources"]["size"],d["attempts"][1]["sources"]["size"])
        self.assertIn("    n = size(xs)\n    return 2*n",d["current"])

    def test_unusable_and_independent(self):
        d,r = self.produce("keepunit",[self.wrong,"{}","    return 2*size(xs)"],self.order)
        self.assertEqual(r["status"],"Review")
        self.assertEqual(len(events(d,"discard")),1)
        self.assertEqual(len(events(d,"splice")),1)

    def test_regression_rejected(self):
        d,r = self.produce("keepunit",[self.wrong,json.dumps(dict(self.edit,replacement="return 4")),
                                     "    return 2*size(xs)"],self.order)
        self.assertEqual(d["attempts"][1]["selected"],1)
        self.assertEqual(r["status"],"Review")

    def test_no_interference(self):
        d,r = self.produce("keepunit",[lab.GOOD])
        self.assertEqual(r["calls"],1)

    def test_bounds(self):
        for a,b in ((1,1),(0,4),(3,2),(2,7),(2.0,2)):
            self.assertFalse(splice(self.wrong+"\n",dict(self.edit,first=a,last=b)))
