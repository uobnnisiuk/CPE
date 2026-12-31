import unittest
from unittest.mock import patch

import test_e107 as lab
from test_block210 import BASE
from test_composition215 import job
from test_construct import events
from test_relations237 import request, BAD, GOOD, READY, PAIRS, FINISH
from cpe.studio import conditions, runtime


def plans(book):
    return sorted(events(book,"viewpoint"),key=lambda v:v["slot"])


class Processing(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_unchanged_success_recovery_budget(self):
        for block in "ab":
            for style in ("tuned","pivotwork","combined"):
                mode = "base"+style+block
                self.assertEqual(runtime.allocation(mode),runtime.allocation("basereclaim"+block))
                for body in (GOOD,GOOD+"\ndef part_1(xs): return xs"):
                    d,s = self.produce(mode,[body],request())
                    self.assertEqual((s["status"],s["calls"]),("Review",1))
                    self.assertEqual(plans(d),[])
                    self.assertEqual("part_1" in body,len(d["attempts"])==2)

    def test_same_commission_variants_and_data_only(self):
        draft = dict(trace=dict(conditions=[dict(name="other",result="private supplier"),
            dict(name="x",result="unobserved"),dict(name="x",result="passed"),
            dict(name="x",result="item <|a|>")]))
        msg = dict(text="question",start="def x(xs):\n")
        for name in ("role","example","both"):
            tuned = conditions.apply(msg,draft,"x",name)
            self.assertEqual(tuned["start"],msg["start"])
            self.assertNotIn("supplier",tuned["text"])
            self.assertNotIn("<|",tuned["text"])
            self.assertEqual("item < " in tuned["text"],name!="role")
            self.assertEqual(conditions.ROLE in tuned["text"],name!="example")
        self.assertEqual(msg["text"],"question")
        draft["trace"]["conditions"][-1]["result"]="!"*321
        self.assertEqual(conditions.apply(msg,draft,"x","example"),msg)

    def test_cycle_beyond_last_result_and_control_unchanged_by_tuning(self):
        live = READY+"\n"+PAIRS
        new = "def pairs(xs): return [0 for x in xs]"
        for style in ("pivotwork","combined"):
            d,s = self.produce("base"+style+"a",[live,new,PAIRS,GOOD],request())
            p = plans(d)
            self.assertEqual([a["target"] for a in p],["pairs","pairs",""])
            self.assertEqual(p[-1]["blocked"]["pairs"],dict(steps=[1,3],reason="public recurrence"))
            self.assertEqual(self.messages[0],self.messages[-1])
            self.assertEqual(s["calls"],4)

    def test_same_public_trace_can_change_target(self):
        for style in ("pivotwork","combined"):
            with patch("cpe.studio.composition.direction",return_value=None):
                d,s = self.produce("base"+style+"a",[BAD,PAIRS,READY,FINISH],request())
            p = plans(d)
            self.assertEqual([v["target"] for v in p],["pairs","trays","pairs"])
            self.assertEqual(p[1]["reason"],"different unresolved report")
            self.assertEqual(p[2]["blocked"],{})
            self.assertEqual(s["status"],"Review")
        d,s = self.produce("basetuneda",[BAD,PAIRS,PAIRS,GOOD],request())
        self.assertEqual([p["target"] for p in plans(d)][:2],["pairs","pairs"])

    def test_same_refusal_does_not_imply_a_measured_error(self):
        invalid = PAIRS+"\ndef part_1(xs): return xs"
        d,s = self.produce("basecombinedb",[READY+"\n"+PAIRS,invalid,invalid,GOOD],request())
        v = plans(d)
        self.assertFalse(v[1]["blocked"])
        self.assertEqual(v[2]["blocked"]["pairs"]["reason"],"repeated refusal")
        self.assertEqual(v[2]["target"],"")
        self.assertEqual(s["status"],"Review")

    def test_reuse_confirmed_only_with_reserve_and_gate(self):
        for style in ("pivotwork","combined"):
            d,s = self.produce("base"+style+"a",[BASE],job())
            self.assertEqual((s["calls"],s["status"]),(1,"Review"))
            left,right = d["attempts"]
            self.assertEqual(right["plan"]["route"],"synthesis")
            self.assertEqual(left["units"]["levels"],right["units"]["levels"])
            self.assertEqual(left["sources"]["levels"],right["sources"]["levels"])
            self.assertEqual(right["screen"]["verdict"],"Pass")
            self.assertEqual(events(d,"synthesis")[0]["reserved"],4)
        with patch("cpe.studio.reinvest.fits",side_effect=lambda cell,outputs,n:n==1):
            d,s = self.produce("basecombineda",[BASE,right["units"]["sums"]],job())
            self.assertEqual(s["calls"],2)
            self.assertFalse(events(d,"synthesis"))

    def test_public_direction_is_only_a_repair_priority(self):
        spec = job()
        spec["api"][0].update(name="values",purpose="values")
        spec["api"].reverse()
        raw = BASE.replace("x*2","x*3").replace("levels","values")
        d,s = self.produce("basepivotworka",[raw,"    return [x*2 for x in xs]"],spec)
        v, = plans(d)
        self.assertEqual((v["ordinary"],v["target"]),("sums","values"))
        self.assertEqual((s["calls"],s["status"]),(2,"Review"))

    def test_uncertain_supplier_does_not_permanently_override_target(self):
        spec = job()
        spec["api"][0].update(name="values",purpose="values")
        spec["api"].reverse()
        raw = BASE.replace("x*2","x*3").replace("levels","values")
        other = "    return [x*4 for x in xs]"
        d,s = self.produce("basepivotworkb",[raw,other,other,
                   "    return [sum(xs[i:i+2])*2 for i in range(0,len(xs),2)]",
                   "    return [x*2 for x in xs]"],spec)
        v = plans(d)
        self.assertEqual([r["target"] for r in v],["values","values","sums","values"])
        self.assertEqual(v[2]["ordinary"],"")
        self.assertEqual(s["status"],"Review")
