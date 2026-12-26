"""Synthetic scoped measurements only, no campaign outcomes in these tests."""
import json
from types import SimpleNamespace
import unittest

import test_e107 as lab
from cpe.studio import reinvest, runtime

ARG = dict(kind="argument", request="Explain.", files={"a.md":"Note."})
NEW = "The new conclusion follows from testing the relationship and comparing the values over the requested range."


def choose(activity, target="all"):
    return json.dumps(dict(gap="gap", activity=activity,target=target,task="Check the requested property."))


def interpretation(choice):
    return json.dumps(dict(operation="on line 3",scope="these inputs",
                           consequence="check a rival interpretation",choice=choice))


def entries(data, kind):
    return [n["value"] for n in data["trial_graph"]["nodes"].values() if n["kind"]==kind]


class Transition(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_keep_or_stop_direct(self):
        data, stats = self.produce("reinvest",[lab.ANSWER,choose("keep")],ARG)
        self.assertEqual((stats["calls"],stats["tools"],data["stop"]),(2,2,"retain"))
        data, stats = self.produce("reinvest",[lab.GOOD])
        self.assertEqual((stats["calls"],stats["status"]),(1,"Review"))
        self.assertEqual(runtime.allocation("reinvest"),runtime.allocation("openlab"))

    def test_follow_up_and_write(self):
        data,stats = self.produce("reinvest", [lab.ANSWER,choose("measure"),
            "    x=71002\n    return x",interpretation("replace"),
            "    y=3237\n    return y*2",interpretation("use"),NEW,choose("keep")],ARG)
        self.assertIn("71002",self.messages[4])
        self.assertNotIn("71002",self.messages[6])
        self.assertIn("6474",self.messages[6])
        self.assertNotIn(lab.ANSWER,self.messages[6])
        self.assertEqual(data["current"],NEW+"\n")
        self.assertEqual((stats["calls"],stats["tools"]),(8,5))
        ref = entries(data,"application")[0]["appraisal"]
        self.assertEqual(data["trial_graph"]["nodes"][ref]["kind"],"appraisal")

    def test_failing_experiment_then_recovery(self):
        data,stats = self.produce("reinvest",[lab.ANSWER,choose("measure"),
             "    import sys","    return 30584",interpretation("discard"),NEW,choose("keep")],ARG)
        self.assertIn("Error:",self.messages[3])
        self.assertNotIn("30584",self.messages[5])
        self.assertIsNone(entries(data,"application")[0]["appraisal"])
        self.assertEqual(stats["status"],"Review")

    def test_duplicate_releases_reserve(self):
        raw="    return 1234"
        data,stats = self.produce("reinvest",[lab.ANSWER,choose("measure"),raw,
                                    interpretation("replace"),raw,"Short",choose("keep")],ARG)
        self.assertEqual(len(entries(data,"measurement")),1)
        self.assertEqual(stats["tools"],4)
        self.assertEqual(data["first"],data["current"])

    def test_reserve_for_last_write_and_qa(self):
        script=[lab.ANSWER,choose("measure")]
        for i in range(3):
            script += ["    return "+str(i),interpretation("replace" if i<2 else "use")]
        data,stats = self.produce("reinvest",script+[NEW],ARG)
        self.assertEqual(stats["calls"],9)
        self.assertEqual(data["current"],NEW+"\n")
        self.assertIn(["use","discard"],[x["options"] for x in entries(data,"appraisal")])
        self.assertEqual(data["stop"],"reserve")

    def test_component_reuse_and_current_case(self):
        data,stats = self.produce("reinvest",[lab.BAD,choose("revise","twice"),"def twice(xs): return 2*size(xs)"])
        self.assertEqual(stats["reused"],1)
        self.assertIn("First failing public call",self.messages[1])
        self.assertEqual(stats["status"],"Review")
        self.assertEqual(data["attempts"][1]["added"],[2])

    def test_quota_uses_whole_context_and_final_tool(self):
        caps=dict(calls=3,tokens=24576,output=2430,tools=3,context=8192)
        spent=dict(calls=0,input_tokens=0,output_tokens=0,tools=0)
        cell=SimpleNamespace(inference_limits=caps,totals=spent)
        args=(cell,[1200,390,840],2)
        self.assertTrue(reinvest.fits(*args))
        for k in spent:
            spent[k]=1
            self.assertFalse(reinvest.fits(*args))
            spent[k]=0
