"""The observed version, chosen unit and actually installed code need not agree."""
import json
import unittest
import test_e107 as lab
from test_construct import events
from cpe.studio import runtime


def probe(scope="local"):
    return json.dumps(dict(change=[3],prediction="different result",scope=scope))


class Replan(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_measurements_shared_until_repair(self):
        self.assertEqual(runtime.allocation("observedpair"), runtime.allocation("replan"))
        old,stats = self.produce("observedpair",[lab.BAD,probe(),"    return 2*size(xs)"])
        prior = self.messages
        new,r = self.produce("replan",[lab.BAD,probe(),lab.GOOD])
        self.assertEqual(prior[:2],self.messages[:2])
        self.assertEqual(events(old,"measurement"),events(new,"measurement"))
        self.assertEqual((stats["calls"],r["calls"],r["status"]),(3,3,"Review"))
        change, = events(new,"scope")
        self.assertEqual((change["tentative"],change["unit"],change["admitted"]),("twice",None,True))
        self.assertEqual(new["attempts"][1]["plan"]["target"],"all")
        self.assertNotIn("Only the function body",self.messages[2])

    def test_other_target_and_preserve(self):
        bad = lab.BAD.replace("len(xs)","0")
        d,r = self.produce("replan",[bad,probe(),"def twice(xs): return 2*size(xs)","    return len(xs)"])
        a,b,c = d["attempts"]
        self.assertEqual((b["plan"]["target"],c["plan"]["target"]),("twice","size"))
        self.assertEqual(a["sources"]["size"],b["sources"]["size"])
        self.assertEqual(b["sources"]["twice"],c["sources"]["twice"])
        self.assertEqual((r["calls"],r["status"]),(4,"Review"))

    def test_regression_does_not_displace_base(self):
        d,r = self.produce("replan",[lab.BAD,probe("rebuild"),"def size(xs): return 0","    return 2*size(xs)"])
        self.assertEqual([x["selected"] for x in d["attempts"]],[1,1,3])
        self.assertEqual(d["attempts"][1]["lost"],[1])

    def test_ambiguous_output_is_not_a_new_version(self):
        for bad in ["def unknown(xs): return xs","return 2",lab.GOOD+"\ndef size(xs): return 1"]:
            d,r = self.produce("replan",[lab.BAD,probe(),bad,"    return 2*size(xs)"])
            self.assertEqual((r["calls"],len(d["attempts"])),(4,2))
            self.assertEqual(events(d,"discard"),[dict(reason="ambiguous repair scope")])

    def test_direct_and_unmeasured_paths(self):
        _,r = self.produce("replan",[lab.GOOD])
        self.assertEqual(r["calls"],1)
        d,r = self.produce("replan",[lab.BAD,"{}","    return 2*size(xs)"])
        self.assertFalse(events(d,"measurement"))
        self.assertNotIn("tentative",events(d,"scope")[0])
        self.assertIn("Only the function body",self.messages[2])
