import unittest
import test_e107 as lab
from test_block210 import BASE, order, XS
from test_construct import events
from test_shape207 import draft
from cpe.studio import bridge, composition, runtime, workshop


class Handoff(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_joint_choice_and_recheck(self):
        spec = order([[x*2 for x in xs] for xs in XS])
        d = draft(BASE,spec)
        job = bridge.opportunity(spec,d)
        ops = composition.matches(job)
        self.assertEqual(len(ops),1)
        self.assertEqual(ops[0]["reduce"],"sum(part)")
        data,r = self.produce("baseadapta",[BASE,'{"choice":"A"}'],spec)
        self.assertEqual((r["calls"],r["status"]),(2,"Review"))
        a,b = data["attempts"]
        self.assertEqual(a["sources"]["levels"],b["sources"]["levels"])
        self.assertEqual(b["trace"]["calls"]["sums"]["uses"],["levels"])
        self.assertEqual(events(data,"handoff")[0]["action"],"select")
        self.assertEqual(events(data,"connection")[0]["choice"],"A")
        self.assertEqual(runtime.allocation("largeadapta"),runtime.allocation("baseunita"))

    def test_hold_restores_usual_work_and_completion_skips(self):
        spec = order([[x*2 for x in xs] for xs in XS])
        code = "    return [sum(levels(xs)[i:i+2]) for i in range(0,len(xs),2)]"
        data,r = self.produce("baseadaptb",[BASE,'{"choice":"hold"}',code],spec)
        self.assertEqual((r["calls"],r["status"]),(3,"Review"))
        self.assertEqual(len(events(data,"handoff")),1)
        data,r = self.produce("baseadaptb",[data["current"]],spec)
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(data,"handoff"))

    def test_missing_relation_falls_back_to_authorship(self):
        spec = order([[x+2 for x in xs] for xs in XS])
        data,r = self.produce("baseadapta",[BASE,"    return [sum(x+2 for x in xs[i:i+2]) for i in range(0,len(xs),2)]"],spec)
        self.assertEqual(r["status"],"Review")
        self.assertEqual(events(data,"handoff")[0]["action"],"write")
        self.assertIn("Current module (data)",self.messages[1])

    def test_guard_before_reduction_preserves_boundaries(self):
        spec = order([[int(x>0) for x in xs] for xs in XS])
        d = draft(BASE,spec)
        job = bridge.opportunity(spec,d)
        choices = list(composition.partitions(job))
        self.assertTrue(any(c["guard"]=="now > 0" for c in choices))
        for option in choices:
            body = composition.render(job,option)
            module = workshop.combine(d,job["target"],body)
            self.assertEqual(draft(module,spec)["screen"]["verdict"],"Pass")

    def test_lengths_ambiguous_values_disambiguate(self):
        seq = [7,2,8,3,1,9,2]
        job = dict(examples=[dict(history=xs,xs=xs,needed=[sum(xs[i:i+4]) for i in range(0,len(xs),4)])
                             for xs in (seq,seq[::-1])])
        self.assertEqual(list(composition.partitions(job)),[dict(kind="partition",guard=None,width=4,reduce="sum(part)")])

    def test_existing_chain_needs_no_rewrite(self):
        spec = order([[x+1 for x in xs] for xs in XS])
        raw = BASE+"def part_1(xs): return xs\n"
        data,r = self.produce("baseadapta",[raw],spec)
        self.assertEqual((r["status"],r["calls"]),("Review",1))
        self.assertEqual([d["plan"]["route"] for d in data["attempts"]],["direct","trim","salvage"])
        self.assertTrue(events(data,"reduction")[0]["edit"]["retained"])
        self.assertFalse(events(data,"handoff"))
