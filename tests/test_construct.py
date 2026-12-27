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


class Example(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_use_disagreement(self):
        data,r = self.produce("exemplify",[lab.BAD,
            "    return {'double':xs[1]==2*len(xs[0])}", "    return 2*size(xs)"])
        self.assertEqual(events(data,"paired")[0]["outcome"],"separates this pair")
        self.assertIn("double",self.messages[-1])
        self.assertEqual((r["status"],r["calls"]),("Review",3))
        a,b = data["attempts"]
        self.assertEqual(a["sources"]["size"],b["sources"]["size"])

    def test_do_not_pass_known_bad_condition(self):
        data,r = self.produce("exemplify",[lab.BAD,
            "    return {'bad_rule':False}", "    return 2*size(xs)"])
        self.assertEqual(events(data,"paired")[0]["outcome"],"rejects required output")
        self.assertNotIn("bad_rule",self.messages[-1])
        self.assertEqual(r["status"],"Review")

    def test_separate(self):
        from cpe.studio.construct import distinguish
        self.assertEqual(distinguish(dict(ok=True,value=[{"a":True}]*2)),"misses public failure")
        for pair in (None,[],[{},{}],[{"a":1},{"a":0}],[{"a":True},{"b":False}]):
            self.assertEqual(distinguish(dict(ok=True,value=pair)),"unobserved")
        data,r = self.produce("exemplify",[lab.GOOD])
        self.assertEqual(r["calls"],1)

    def test_cannot_toggle_shared_input(self):
        data,r = self.produce("exemplify",[lab.BAD,
            "    xs[0][0] = 3 - xs[0][0]\n    return {'ok':xs[0][0]==2}", "    return 2*size(xs)"])
        self.assertEqual(events(data,"paired")[0]["outcome"],"unobserved")
        self.assertEqual(r["status"],"Review")
