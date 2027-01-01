"""One provisional relation may prompt another attempt but cannot accept it."""
import json
import copy
import unittest

import test_e107 as lab
from test_construct import events
from test_regroup252 import contract as original
from cpe.studio import crosscheck, runtime

def contract():
    task = copy.deepcopy(original())
    task["files"]["spec.md"] = "Include all elements in any order."
    return task


CLAIM = dict(move="rows",quote="Include all elements in any order.")
BIASED = "def size(xs): return 0 if not xs else xs[-1]\ndef twice(xs): return 2*size(xs)"


class Relation(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_answer_in_question(self):
        order = contract()
        question = crosscheck.ordering(order,crosscheck.changes(order))
        self.assertNotIn("expected",question["text"])
        self.assertNotIn("def size",question["text"])
        self.assertEqual(runtime.allocation("baserelationb"),runtime.allocation("basepairworkb"))

    def test_distinguishes_consistent_wrong_pair(self):
        data,r = self.produce("baserelationa",[BIASED,json.dumps(CLAIM),lab.GOOD],contract())
        self.assertEqual([d["plan"]["route"] for d in data["attempts"]],["direct","relation"])
        before,after = sorted(events(data,"relation-check"),key=lambda x:x["screen"]["verdict"])
        self.assertEqual(len(before["screen"]["failures"]),2)
        self.assertEqual(after["screen"]["verdict"],"Pass")
        self.assertEqual((r["status"],r["calls"]),("Review",3))
        self.assertIn("return len(xs)",data["current"])

    def test_invalid_or_unattributed_proposal(self):
        for reply in ["{}",json.dumps(dict(CLAIM,move="none")),json.dumps(dict(CLAIM,quote="unseen clause"))]:
            data,r = self.produce("baserelationa",[lab.GOOD,reply],contract())
            self.assertEqual(r["calls"],2)
            self.assertFalse(events(data,"relation-check"))
            self.assertEqual(data["current"],data["first"])

    def test_supplement_does_not_replace_original_gate(self):
        for other in [BIASED,lab.GOOD.replace("len(xs)","2"),"pass"," "]:
            data,r = self.produce("baserelationb",[BIASED,json.dumps(CLAIM),other],contract())
            self.assertEqual(data["current"],data["first"])
            self.assertEqual(r["calls"],3)
            if "return 2\n" in other:
                self.assertEqual(events(data,"relation-use"),[dict(step=2,selected=1)])

    def test_matching_original_not_rewritten(self):
        data,r = self.produce("baserelationa",[lab.GOOD,json.dumps(CLAIM)],contract())
        self.assertEqual((len(data["attempts"]),r["calls"]),(1,2))
        self.assertEqual(len(events(data,"relation-check")),1)

    def test_scope_or_contract_absent(self):
        data,r = self.produce("baserelationa",[lab.GOOD],original())
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(data,"relation-spec"))
        self.assertEqual(crosscheck.anchors(contract(),dict(units={})),set())

    def test_public_refutation(self):
        o = contract()
        for a in o["api"]:
            a["tests"].append(dict(args=[[2,1]],expected=10))
            a["tests"].append(dict(args=[[3,4]],expected=20))
        opts = crosscheck.changes(o)
        self.assertEqual(crosscheck.relation(o,opts,CLAIM,set())["reason"],"public contradiction")
        o["api"][0]["tests"].pop()
        self.assertEqual(crosscheck.changes(o),{})

    def test_no_new_input(self):
        o = contract()
        for a in o["api"]:
            a["tests"][0]["args"] = [[1,1]]
        data,r = self.produce("baserelationb",[lab.GOOD],o)
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(data,"relation-spec"))
