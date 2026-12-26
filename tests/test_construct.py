import unittest
import test_e107 as lab


def events(data, kind):
    return [n["value"] for n in data["trial_graph"]["nodes"].values() if n["kind"]==kind]


class Construction(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_stop_pass(self):
        data, r = self.produce("construct",[lab.GOOD])
        self.assertEqual((r["status"],r["calls"]),("Review",1))
        self.assertFalse(events(data,"situation"))

    def test_measure_then_build(self):
        data, r = self.produce("construct",[lab.BAD,"use size","    return 2*size(xs)"])
        self.assertEqual(r["status"],"Review")
        a,b = data["attempts"]
        self.assertEqual(a["sources"]["size"],b["sources"]["size"])
        self.assertEqual(events(data,"effect")[0]["gain"],[2])
        evidence = events(data,"situation")[0]["failed"]
        self.assertEqual([x["value"] for x in evidence["actual"]],[2,2])
        self.assertEqual(evidence["required"]["expected"],4)

    def test_refused_scope_then_rebuild(self):
        data, r = self.produce("construct",[lab.BAD,"wrong","    return 1\ndef size(xs): return 99","switch",lab.GOOD])
        self.assertEqual(r["status"],"Review")
        a,b,c = data["attempts"]
        self.assertEqual((b["selected"],c["selected"]),(1,3))
        self.assertEqual(events(data,"situation")[-1]["number"],1)

    def test_rebuild_no_layout(self):
        data, r = self.produce("construct",["bad",lab.GOOD])
        self.assertEqual(r["status"],"Review")
        self.assertFalse(events(data,"measurement"))
