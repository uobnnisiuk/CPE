import unittest
from pathlib import Path
from types import SimpleNamespace

import test_e107 as lab
from test_construct import events
from cpe.plant import decode, read
from cpe.studio import components, construct, runtime
from study_outcome import receipts
from study_prefix223 import assemble

ROOT = Path(__file__).resolve().parents[1]


class ActivitySelection(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_public_success_or_valid_local_uses_no_extra_call(self):
        for replies in ([lab.GOOD],[lab.GOOD+"\ndef part_1(xs):return 1"],
                        [lab.BAD,"    return 2*size(xs)"]):
            d,s = self.produce("baseallocatea",replies)
            self.assertEqual(s["status"],"Review")
            self.assertEqual(s["calls"],len(replies))
            for key in ("piece-spec","preparation","repair-facts","composition"):
                self.assertFalse(events(d,key))
        self.assertEqual(runtime.allocation("baseallocatea"),runtime.allocation("baseunita"))

    def test_no_layout_uses_g1_and_reserves_repair(self):
        d,s = self.produce("baseallocatea",["bad","    return len(xs)","    return 99999",
                                            "    return 2*size(xs)"])
        self.assertEqual((s["status"],s["calls"]),("Review",4))
        self.assertEqual({r["target"]:r["outcome"] for r in events(d,"piece-result")},
                         {"size":"consistent","twice":"contradiction"})
        self.assertNotIn("99999",self.messages[-1])
        self.assertTrue(all('"tests"' not in m for m in self.messages[1:3]))
        self.assertEqual(d["attempts"][1]["trace"]["passed"],[1])

    def test_repeated_failure_routes_verified_positive_only(self):
        d,s = self.produce("baseallocatea",[lab.BAD,"    return 99999","    return 0",
                                            "    return 2*size(xs)"])
        self.assertEqual(s["status"],"Review")
        facts, = events(d,"repair-facts")
        self.assertEqual(facts["failed_twice"],1)
        self.assertEqual(facts["installed_matches"][0]["observed"],2)
        self.assertNotIn("99999",self.messages[2])
        self.assertEqual([i for i,m in enumerate(self.messages) if "failed_twice" in m],[2])
        self.assertEqual(d["attempts"][0]["sources"]["size"],d["attempts"][-1]["sources"]["size"])

    def test_unmeasured_is_not_a_refutation(self):
        def obj(result):
            return dict(trace=dict(conditions=[dict(case=1,name="size",result=result)]),
                        plan=dict(target="size"))
        for x in ("unobserved","passed"):
            for earlier,later in [(x,"wrong"),("wrong",x)]:
                self.assertIsNone(construct.repair_facts(lab.ORDER,("size",[],[]),
                                  (obj(earlier),obj(later))))

    def test_cannot_afford_the_follow_up(self):
        for key,value in [("calls",2),("tools",6),("tokens",12000),("output",1800)]:
            limits = runtime.allocation("baseallocatea").copy()
            limits[key] = value
            cell = SimpleNamespace(style="allocate",totals=dict(tools=0,calls=0,
                                   input_tokens=0,output_tokens=0),inference_limits=limits)
            empty = dict(screen=dict(verdict=None),trace=dict(conditions=[]),units={})
            components.develop(cell,lab.ORDER,lambda:empty,self.fail,self.fail,self.fail,
                               self.fail,lambda:5)

    def test_public_reuse_connects_only_after_new_evidence(self):
        order = decode(read(ROOT/"examples/e222/q1.json"))
        first,second = [a["name"] for a in order["api"]]
        source = decode(read(ROOT/"records/e222/early.json"))["models"][first]["base72B"]["spec"]
        bad = "def "+first+"(xs): return []\ndef "+second+"(xs): return []"
        d,s = self.produce("baseallocatea",[bad,source.split("\n",1)[1]],order)
        self.assertEqual((s["status"],s["calls"]),("Review",2))
        self.assertEqual(d["attempts"][-1]["plan"]["route"],"combine")
        self.assertEqual(d["attempts"][-1]["sources"][first],d["attempts"][-2]["sources"][first])

    def test_preserve_actual_e224_opportunities(self):
        from cpe.plant import version
        for b in "ab":
            o,d,calls = receipts(ROOT/"records/e224","baseunit"+b,"q1")
            replay = assemble(o,"baseallocate"+b,[dict(event="Inference",details=c) for c in calls])
            self.assertEqual(replay["product"],version(d["current"]))
