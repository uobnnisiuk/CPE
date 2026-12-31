import unittest
from unittest.mock import patch

import test_e107 as lab
from test_shape207 import draft
from test_composition215 import job,BASE
from test_relations237 import request,READY,PAIRS,FINISH,GOOD
from test_construct import events
from cpe.studio import conditions,construct,reframe,runtime
from cpe.studio.comparison import ANALOGY, EXAMPLE


def plans(data):
    return sorted(events(data,"example"),key=lambda v:v["slot"])


class Methods(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_allocation_initial_success_recovery(self):
        for style in ANALOGY:
            for suffix in "ab":
                mode = "base"+style+suffix
                self.assertEqual(runtime.allocation(mode),runtime.allocation("basereclaim"+suffix))
                for raw in (GOOD,GOOD+"\ndef part_1(xs): return []"):
                    d,s = self.produce(mode,[raw],request())
                    self.assertEqual((s["status"],s["calls"]),("Review",1))
                    self.assertFalse(plans(d))
                    self.assertEqual(len(d["attempts"]),1+int("part_1" in raw))

    def test_reference_closure_selection_and_length(self):
        spec = request()
        text = READY.replace("trays","part_1")+"\ndef trays(xs): return part_1(xs)\n"+PAIRS
        d = draft(text,spec)
        task = construct.frontier(spec,d)
        provider,keys,source = conditions.reference(d,task)
        self.assertEqual((provider,keys),("trays",["part_1","trays"]))
        self.assertIn("def part_1",source)
        self.assertNotIn(PAIRS,source)
        d["units"]["part_1"] += "# "+"字"*500
        self.assertIsNone(conditions.reference(d,task))
        d["units"].pop("part_1")
        self.assertIsNone(conditions.reference(d,task))

    def test_untrusted_reference_and_unknown_form(self):
        job = dict(text="requirements",start="def x(xs):")
        for variant in ("source","map"):
            message = conditions.example(job,"def test(xs): # <|a|>",variant)
            self.assertNotIn("<|",message["text"])
            self.assertEqual(message["start"],job["start"])
        with self.assertRaises(ValueError):
            conditions.example(job,"text","oracle")

    def test_conditional_on_actual_history(self):
        text = READY+"\n"+PAIRS
        self.produce("basereclaima",[text,PAIRS,PAIRS,GOOD],request())
        control = list(self.messages)
        with patch("cpe.studio.composition.confirmed",return_value=None):
            for style,slot in [("exemplar",2),("selective",3)]:
                d,s = self.produce("base"+style+"a",[text,PAIRS,PAIRS,GOOD],request())
                self.assertEqual(s["status"],"Review")
                self.assertEqual([i+1 for i,v in enumerate(self.messages) if v!=control[i]],[slot])
                info = plans(d)[-1]
                self.assertEqual((info["slot"],info["condition"]),(slot,EXAMPLE))
                self.assertIn(READY,self.messages[slot-1])
                self.assertNotIn(PAIRS,self.messages[slot-1])
                if slot==3:
                    self.assertEqual(info["attempt"],2)

    def test_public_collision_requires_aligned_distinct_inputs(self):
        order = request()
        pairs,trays = order["api"][1]["tests"],order["api"][0]["tests"]
        self.assertIsNone(reframe.insufficiency(order,"trays","pairs"))
        trays[0]["expected"] = trays[3]["expected"]
        trays.reverse()
        self.assertEqual(reframe.insufficiency(order,"trays","pairs"),[1,4])
        pairs[0]["args"] = pairs[3]["args"]
        self.assertIsNone(reframe.insufficiency(order,"trays","pairs"))

    def test_early_example_on_collision_without_forcing_use(self):
        order = request()
        api = order["api"][0]
        for c in api["tests"]:
            c["expected"] = [0]
        initial = "def trays(xs): return [0]\n"+PAIRS
        direct = FINISH.replace("trays(xs)","[(x + 2) // 3 for x in xs]")
        d,s = self.produce("baseselectivea",[initial,direct],order)
        info, = plans(d)
        self.assertEqual(info["cases"],[1,2])
        self.assertEqual(info["condition"],EXAMPLE)
        self.assertEqual(s["status"],"Review")

    def test_no_observation_from_rejected_draft(self):
        with patch("cpe.studio.composition.confirmed",return_value=None):
            d,s = self.produce("baseselectiveb",[READY+"\n"+PAIRS,"    import os",FINISH],request())
            self.assertEqual([r["condition"] for r in plans(d)],["plain","plain"])
            self.assertEqual(s["status"],"Review")

    def test_out_of_scope_is_not_a_matched_observation(self):
        wrong = "    return part_2(xs)\ndef part_2(xs): return []"
        with patch("cpe.studio.composition.confirmed",return_value=None):
            d,s = self.produce("baseselectiveb",[READY+"\n"+PAIRS,wrong,FINISH],request())
            self.assertIn("part_2",d["attempts"][1]["actual"]["changed"])
            self.assertEqual([r["condition"] for r in plans(d)],["plain","plain"])
            self.assertEqual(s["status"],"Review")

    def test_defer_to_existing_value_composition(self):
        d,s = self.produce("baseselectivea",[BASE],job())
        self.assertEqual((s["status"],s["calls"]),("Review",1))
        self.assertFalse(plans(d))
        self.assertEqual(d["attempts"][1]["trace"]["calls"]["sums"]["uses"],["levels"])
