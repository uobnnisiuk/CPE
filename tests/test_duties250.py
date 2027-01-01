import unittest
from copy import deepcopy

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime
from cpe.plant import version

SIZE = "    return len(xs)"
TWICE = "    return 2*len(xs)"
WRONG = "    return 0"


class Duties(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_initial_module_and_no_repurchase(self):
        for arm in ("unitfirst","retune","ifblocked"):
            stopped = ["not python"] if arm=="ifblocked" else []
            mode = "base"+arm+"b"
            self.assertEqual(runtime.allocation(mode),runtime.allocation("basereclaimb"))
            data,stats = self.produce(mode,stopped+[SIZE,WRONG,TWICE])
            self.assertEqual((stats["status"],stats["calls"]),("Review",len(stopped)+3))
            specs = sorted(events(data,"duty-spec"),key=lambda r:r["slot"])
            self.assertEqual([r["target"] for r in specs],["size","twice","twice"])
            self.assertEqual(specs[-1]["position"],"" if arm=="unitfirst" else "front")
            self.assertEqual(specs[1]["instructions"]==specs[-1]["instructions"],arm=="unitfirst")
            self.assertTrue(all(r["order"]==version(lab.ORDER) for r in specs))
            joined, = events(data,"duty-assembly")
            self.assertEqual(joined["product"],version(data["current"]))
            self.assertEqual(data["attempts"][-1]["screen"]["checked"],2)
            self.assertIn(SIZE,data["current"])
            self.assertTrue(TWICE in data["current"] and WRONG not in data["current"])

    def test_prefers_recovery_and_ordinary_local(self):
        for replies in ([lab.GOOD],[lab.GOOD+"\ndef part_1(xs): return xs"],
                        [lab.BAD,"    return size(xs)*2"]):
            data,stats = self.produce("baseifblockeda",replies)
            self.assertEqual(stats["status"],"Review")
            self.assertFalse(events(data,"duty-spec"))

    def test_refusal_cannot_replace_or_occupy_a_part(self):
        cross = "    return twice(xs)"
        data,stats = self.produce("baseretunea",[cross,TWICE,cross,lab.GOOD])
        self.assertEqual((stats["calls"],stats["status"]),(4,"Review"))
        self.assertFalse(events(data,"duty-assembly"))
        self.assertEqual(len(events(data,"duty-result")),3)
        self.assertEqual(events(data,"assembly-deferred")[0]["available"],["twice"])
        self.assertEqual(data["attempts"][0]["plan"]["route"],"direct")

    def test_conflicting_evidence_does_not_overwrite(self):
        order = deepcopy(lab.ORDER)
        order["api"][0]["tests"].append(dict(args=[[1]],expected=1))
        data,stats = self.produce("baseretunea",["    return 2",TWICE,"    return 1",SIZE],order)
        results = sorted(events(data,"duty-result"),key=lambda r:r["slot"])
        self.assertEqual([(r["passed"],r["retained"]) for r in results],
                         [([1],True),([1],True),([2],False)])
        self.assertIn("return 2\n",data["attempts"][0]["text"])
        self.assertEqual(stats["status"],"Review")

    def test_capacity_and_single_product(self):
        from cpe.studio.components import from_request
        from types import SimpleNamespace
        cell = SimpleNamespace(style="unitfirst",inference_limits=runtime.allocation("baseunitfirsta"),
                               totals=dict(calls=3,tools=3,input_tokens=2000,output_tokens=300))
        def fail(*args):
            self.fail("No path to a whole product")
        from_request(cell,lab.ORDER,fail,fail,fail,fail,reserve_whole=True)
        cell.totals["calls"]=0
        from_request(cell,dict(lab.ORDER,api=lab.ORDER["api"][:1]),fail,fail,fail,fail,
                     reserve_whole=True)

    def test_standalone_pass_before_whole_and_separate_link_check(self):
        for arm in ("unitfirst","retune"):
            d,s = self.produce("base"+arm+"a",[SIZE,TWICE])
            self.assertEqual((s["calls"],s["tools"],s["status"]),(2,4,"Review"))
            self.assertEqual(len(events(d,"duty-result")),2)
            self.assertEqual(len(d["attempts"]),1)
            self.assertEqual(d["attempts"][0]["plan"]["route"],"assemble")
