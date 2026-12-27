import unittest

from cpe.studio import interventions as partial, runtime
from test_construct import events
import test_e107 as lab


class Intervention(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_same_attempts_no_added_inference(self):
        self.assertEqual(runtime.allocation("recombine"),runtime.allocation("renewlong"))
        ordinary,r = self.produce("renewlong",[lab.BAD,lab.GOOD])
        data,s = self.produce("recombine",[lab.BAD,lab.GOOD])
        self.assertEqual(data["current"],ordinary["current"])
        self.assertEqual((s["calls"],s["tools"]),(r["calls"],r["tools"]))
        self.assertFalse(events(data,"intervention"))
        self.assertEqual(self.produce("recombine",[lab.GOOD])[1]["calls"],1)

    def test_rejected_donor_restores_a_sibling(self):
        donor = "def size(xs): return 0\ndef twice(xs): return 2*len(xs)"
        d,r = self.produce("recombine",[lab.BAD,donor])
        self.assertEqual((r["status"],r["calls"],r["tools"]),("Review",2,4))
        a,b,c = d["attempts"]
        self.assertEqual((b["added"],b["lost"],b["selected"]),([2],[1],1))
        self.assertEqual((c["base"],c["selected"],c["trace"]["passed"]),(1,3,[1,2]))
        edge, = events(d,"intervention")
        self.assertEqual((edge["donor"],edge["base"],edge["recover"]),(b["candidate"],a["candidate"],[2]))

    def test_same_unit_independent_changes(self):
        order = dict(lab.ORDER,api=[dict(name="size",purpose="size",tests=[
            dict(args=[[]],expected=0),dict(args=[[4]],expected=1)])])
        a = "def size(xs):\n    if not xs:\n        return 0\n    else:\n        return -1"
        b = a.replace("return 0","return 5").replace("-1","len(xs)")
        d,r = self.produce("recombine",[a,b],order)
        self.assertEqual((r["status"],r["calls"]),("Review",2))
        self.assertEqual(d["current"],a.replace("-1","len(xs)")+"\n")
        self.assertTrue(all(v["selected"]==1 for v in d["attempts"][:-1]))

    def test_failed_upstream_transplant_cannot_displace_the_base(self):
        bad = "def size(xs): return 4\ndef twice(xs): return size(xs)"
        d,r = self.produce("recombine",[lab.BAD,bad,lab.GOOD])
        self.assertEqual((r["calls"],r["status"]),(3,"Review"))
        self.assertTrue(events(d,"intervention"))
        self.assertTrue(all(v["selected"]==1 for v in d["attempts"][:-1]))

    def test_no_overdraw(self):
        from types import SimpleNamespace
        limits = runtime.allocation("recombine")
        cell = SimpleNamespace(inference_limits=limits,totals=dict(
            tools=33,calls=2,input_tokens=1,output_tokens=1))
        partial.recover(cell,{},None,{"added":[1]},None,None)
