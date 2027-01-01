import copy
import json
import unittest
from unittest.mock import patch

import test_e107 as lab
from test_construct import events
from cpe.plant import version
from cpe.studio import conditions, runtime, branching
from cpe.studio.instruments import compact


def task():
    order = copy.deepcopy(lab.ORDER)
    order["api"][0]["purpose"] = "Count all the items."
    order["api"][1]["purpose"] = "Give twice the count."
    order["files"]["detail.md"] = "Use all the rows."
    return order


class Assignment(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_same_source_and_scope(self):
        o = task()
        initial = version(o)
        msg = branching.instructions(o,plan=dict(route="local",target="twice"))
        msg["start"] = "def twice(xs):\n"
        phrase = "Assigned output (order data): "+o["api"][1]["purpose"]
        for label in ("front","order","repeat"):
            result = conditions.assignment(msg,o,"twice",label)
            self.assertEqual(result["start"],msg["start"])
            text = result["text"]
            if label=="order":
                self.assertNotEqual(text,msg["text"])
                self.assertEqual(json.loads(text.split("data:\n")[-1]),o)
                self.assertEqual(len(text),len(msg["text"]))
            else:
                self.assertEqual(text,phrase+"\n"+msg["text"] if label=="front" else msg["text"]+"\n"+phrase)
            self.assertEqual(version(o),initial)
            self.assertIs(conditions.assignment(msg,o,"size",label),msg)
            self.assertIs(conditions.assignment(msg,task_with_one(o),"twice",label),msg)
        self.assertIn(compact(o),msg["text"])
        with self.assertRaises(ValueError):
            conditions.assignment(msg,o,"twice","unknown")

    def test_local_opportunity_once_keeps_other_definition(self):
        for variant in ("front","order","repeat"):
            with patch("cpe.studio.comparison.BRIEFING",variant):
                o = task()
                data,stats = self.produce("basebriefinga",[lab.BAD,"    return size(xs)","    return 2*size(xs)"],o)
                self.assertEqual((stats["status"],stats["calls"]),("Review",3))
                assigned, = events(data,"assignment")
                self.assertEqual((assigned["slot"],assigned["target"],assigned["failures"]),(2,"twice",[2]))
                self.assertEqual(assigned["order"],version(o))
                self.assertEqual(assigned["purpose"],version(o["api"][1]["purpose"]))
                self.assertEqual(assigned["position"],variant)
                self.assertNotEqual(self.messages[1],self.messages[2])
                self.assertIn(compact(o),self.messages[2])
                a,_,b=data["attempts"]
                self.assertEqual(a["sources"]["size"],b["sources"]["size"])

    def test_recovery_and_direct_success_need_no_prompt(self):
        for b in "ab":
            self.assertEqual(runtime.allocation("basebriefing"+b),runtime.allocation("basereclaim"+b))
            for body in (lab.GOOD,lab.GOOD+"\ndef part_1(xs): return xs"):
                data,stats = self.produce("basebriefing"+b,[body],task())
                self.assertEqual((stats["calls"],stats["status"]),(1,"Review"))
                self.assertFalse(events(data,"assignment"))

    def test_no_local_work_when_unobserved_or_no_room(self):
        data,stats = self.produce("basebriefinga",["not python",lab.GOOD],task())
        self.assertFalse(events(data,"assignment"))
        self.assertEqual(stats["status"],"Review")
        o = task()
        o["files"].update({k+".md":"x"*1500 for k in "abcd"})
        data,stats = self.produce("basebriefingb",[lab.BAD,"    return 2*size(xs)"],o)
        self.assertFalse(events(data,"assignment"))
        self.assertEqual(stats["status"],"Review")


def task_with_one(o):
    return dict(o,api=o["api"][1:])
