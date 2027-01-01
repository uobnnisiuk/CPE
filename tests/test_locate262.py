"""Public interventions are proposals. They carry no release authority."""
import unittest
from copy import deepcopy
import test_e107 as lab
from test_construct import events
from cpe.studio import runtime, interventions

GOOD = "def size(xs): return len(xs)\ndef twice(xs):\n    return [2*x for x in xs]"
SURPLUS = """def size(xs): return len(xs)
def twice(xs):
    out = [1]
    for x in xs:
        out.append(2*x)
    return out"""


def contract(inputs=((2,3),(4,))):
    o = deepcopy(lab.ORDER)
    o["request"] = "Return size, and separately a list of all elements doubled."
    for index,a in enumerate(o["api"]):
        a["tests"] = [dict(args=[list(xs)],expected=[2*x for x in xs] if index else len(xs))
                      for xs in inputs]
    return o


class Locate(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_complete_or_not_enough_evidence(self):
        self.assertEqual(runtime.allocation("baselocatea"),runtime.allocation("basepairworka"))
        for source,o in [(GOOD,contract()),(SURPLUS,contract(((3,),)))]:
            data,r = self.produce("baselocatea",[source,"    return [2*x for x in xs]"],o)
            self.assertEqual(r["calls"],1 if source==GOOD else 2)
            self.assertFalse(events(data,"counterfactual"))

    def test_public_counterfactual_preserves_sibling(self):
        for source,kind in [(SURPLUS,"surplus"),(GOOD.replace("2*x","(2*x)-1"),"values")]:
            data,r = self.produce("baselocateb",[source],contract())
            a,b = data["attempts"]
            receipt, = events(data,"counterfactual")
            self.assertEqual(receipt["edit"]["kind"],kind)
            self.assertEqual(receipt["product"],b["text"])
            self.assertEqual(receipt["screen"],b["screen"])
            self.assertEqual(a["sources"]["size"],b["sources"]["size"])
            self.assertEqual((b["selected"],r["status"],r["calls"]),(2,"Review",1))

    def test_ablation_refuted_and_ordinary_slot_preserved(self):
        text = SURPLUS.replace("2*x","x").replace("[1]","[1,2,3]")
        data,r = self.produce("baselocatea",[text,"    return [2*x for x in xs]"],contract(((1,),(7,))))
        self.assertEqual(r["calls"],2)
        self.assertFalse(events(data,"counterfactual"))  # no consistent subsequence
        data,r = self.produce("baselocatea",[text,"    return [2*x for x in xs]"],contract(((1,),(1,0))))
        self.assertEqual(len(events(data,"counterfactual")),2)
        self.assertEqual([a["plan"]["route"] for a in data["attempts"]],["direct","isolateunit"])
        self.assertEqual(r["calls"],2)

    def test_persistent_symptom_replaces_one_local_slot(self):
        data,r = self.produce("baselocatea",[GOOD.replace("2*x","x"),"    return list(xs)",
                                 "    return [2*x for x in xs]"],contract())
        reason, = events(data,"restart-duty")
        self.assertEqual(reason["persistent"],[3,4])
        self.assertEqual(reason["slot"],3)
        self.assertEqual(r["calls"],3)
        self.assertEqual(data["attempts"][-1]["plan"]["route"],"isolated")
        self.assertNotIn("actual=",self.messages[2])
        self.assertEqual(r["status"],"Review")

    def test_no_transfer_of_equal_cardinality_or_dependent_evidence(self):
        data,_ = self.produce("baselocateb",[SURPLUS,"    return [2*x for x in xs]"],contract(((2,),)))
        d = data["attempts"][0]
        self.assertIsNone(interventions.discrepancy(contract(((2,),)),d,"twice"))
        d["trace"]["calls"]["size"]["uses"]=["twice"]
        self.assertIsNone(interventions.focus(contract(((2,),)),d))

    def test_failed_restart_has_no_authority_to_replace_or_expand_scope(self):
        for reply in ("    return list(xs)","    return []\ndef size(xs): return 0"):
            data,r = self.produce("baselocateb",[GOOD.replace("2*x","x"),"    return list(xs)",
                            reply,"    return [2*x for x in xs]",GOOD],contract())
            failed = data["attempts"][2]
            self.assertEqual(failed["selected"],failed["base"])
            self.assertEqual(len(events(data,"restart-duty")),1)
            self.assertEqual(r["status"],"Review")

    def test_optional_proposal_over_limit_cannot_end_run(self):
        from unittest.mock import patch
        with patch.object(interventions,"reductions",return_value=[(dict(line=2),"x"*16001)]):
            data,r = self.produce("baselocateb",[SURPLUS,"    return [2*x for x in xs]"],contract())
        self.assertEqual(r["calls"],2)
        self.assertFalse(events(data,"counterfactual"))
        self.assertEqual(r["status"],"Review")
