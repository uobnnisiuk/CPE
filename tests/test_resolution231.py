"""Known public list contracts. Only the normal XRI can execute a submission."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_e107 as lab
from cpe.plant import version
from cpe.studio import crosscheck, resolution, runtime
from test_construct import events

ORDER = deepcopy(lab.ORDER)
for a in ORDER["api"]:
    a["tests"][0]["expected"] = [1,2]

GOOD = "def size(xs): return [1,2]\ndef twice(xs): return size(xs)"
BASE = "def size(xs): return [1,9]\ndef twice(xs): return [1,2]"
FIX = "    return [1,2]"


class Resolution(TestCase):
    produce = lab.LabIntegration.produce

    def test_no_interference_on_complete_work(self):
        for mode in ("basewatcha","baserefocusb"):
            b,s = self.produce(mode,[GOOD],ORDER)
            self.assertEqual((s["calls"],s["tools"],s["status"]),(1,2,"Review"))
            self.assertFalse(events(b,"resolution"))
            self.assertEqual(runtime.allocation(mode),runtime.allocation("baseunita"))

    def test_input_belongs_to_original_order_and_public_loss_preserved(self):
        for reply,decision,held in [("[7,8]","protect",1),("[9,2]","mixed",2),
                                    ("[1,8,8]","protect",1),("[1,0]","unknown",2)]:
            b,s = self.produce("basewatcha",[BASE,"    return "+reply,FIX],ORDER)
            self.assertEqual((s["status"],s["tools"]),("Review",6))
            self.assertEqual(b["attempts"][1]["selected"],held)
            r, = events(b,"resolution")
            self.assertEqual(r["report"]["decision"],decision)
            self.assertEqual(r["report"]["focus"]["expected"],[1,2])
            self.assertEqual(r["report"]["focus"]["input"],[1,2])
            self.assertFalse(events(b,"attention"))

    def test_response_changes_next_request_not_the_contract(self):
        data,s = self.produce("baserefocusa",[BASE,"    return [5]",FIX],ORDER)
        a, = events(data,"attention")
        self.assertEqual((a["source"],a["base"],a["target"]),(2,1,"size"))
        self.assertIn('"expected":[1,2]',self.messages[-1])
        self.assertIn('"active":"prior"',self.messages[-1])
        self.assertEqual(s["status"],"Review")
        self.assertEqual(data["attempts"][-1]["selected"],3)

    def test_same_outputs_can_inform_one_request(self):
        data,_ = self.produce("baserefocusa",[BASE,"    return [1,9]",FIX],ORDER)
        self.assertIn("Both attempts failed",self.messages[-1])
        self.assertEqual(len(events(data,"attention")),1)

    def test_new_match_is_not_a_pass(self):
        b,s = self.produce("basewatchb",[BASE.replace("[1,9]","[]"),"    return [1]",FIX],ORDER)
        self.assertEqual(events(b,"resolution")[0]["report"]["decision"],"advance")
        self.assertEqual(b["attempts"][1]["selected"],2)
        self.assertEqual(s["calls"],3)

    def test_fresh_proposal_is_exercised(self):
        broken = GOOD+"\n"+BASE
        b,s = self.produce("basewatcha",[broken],ORDER)
        self.assertEqual((s["calls"],s["tools"],s["status"]),(1,3,"Review"))
        self.assertEqual(events(b,"extraction")[0]["result"],version(b["current"]))
        self.assertEqual([d["screen"]["checked"] for d in b["attempts"]],[0,2])

    def test_same_source_is_not_sampled_again(self):
        b,s = self.produce("basewatcha",[BASE,"    return [3,4]","    return [3,4]",GOOD],ORDER)
        self.assertEqual((s["tools"],s["calls"]),(7,4))
        self.assertEqual(len(events(b,"resolution")),2)

    def test_unstable_reading_yields_no_verdict(self):
        with patch.object(crosscheck.linked_worker,"sample",return_value=None):
            b,s = self.produce("basewatcha",[BASE,"    return []",FIX],ORDER)
        self.assertEqual(events(b,"resolution")[0]["report"]["decision"],"unknown")
        self.assertEqual(s["status"],"Review")
