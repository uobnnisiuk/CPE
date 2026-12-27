import json
import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime
from cpe.plant import Halt
from studio_evidence import candidates


def vary(value="[1]",scope="local",action="test"):
    return json.dumps(dict(action=action,change=value,prediction="size decreases",scope=scope))


class Reach(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_extra(self):
        for mode in ("learnlong","renewlong","isolateunit"):
            d,r = self.produce(mode,[lab.GOOD])
            self.assertEqual((r["calls"],r["tools"],r["status"]),(1,2,"Review"))
            self.assertFalse(events(d,"intervention"))

    def test_pair(self):
        d,r = self.produce("learnlong",[lab.BAD,vary(),"    return 2*size(xs)"])
        observation, = events(d,"intervention-result")
        runs = observation["report"]["runs"]
        self.assertEqual([(row["output"],row["observed"]) for row in runs],
                         [("twice",2),("size",2),("twice",1),("size",1)])
        self.assertEqual(len(observation["measurements"]),4)
        self.assertEqual((r["calls"],r["tools"],r["status"]),(3,7,"Review"))
        self.assertIn("size decreases",self.messages[2])
        self.assertEqual(d["attempts"][0]["sources"]["size"],d["attempts"][1]["sources"]["size"])

    def test_no_fabrication(self):
        for trial in [vary("[1,2]"),vary("None"),vary("[[1]]"),vary(action="edit"),"{}"]:
            d,r = self.produce("learnlong",[lab.BAD,trial,"    return len(xs)*2"])
            self.assertEqual(r["status"],"Review")
            self.assertFalse(events(d,"measurement"))

    def test_rejected_revision_does_not_replace_base(self):
        d,r = self.produce("learnlong",[lab.BAD,vary(scope="rebuild"),
                 lab.BAD.replace("len(xs)","0"),"    return 2 * size(xs)"])
        self.assertEqual([x["selected"] for x in d["attempts"]],[1,1,3])
        self.assertIn("size decreases",self.messages[-1])
        self.assertIn("return len(xs)",self.messages[-1])
        self.assertEqual(r["status"],"Review")

    def test_long_independent(self):
        bad = [lab.BAD.replace("1*",str(n)+"*") for n in range(3,18)]
        d,r = self.produce("renewlong",bad+[lab.GOOD])
        self.assertEqual((r["calls"],r["status"]),(16,"Review"))
        self.assertEqual(len(set(self.messages)),1)
        self.assertEqual(runtime.allocation("renewlong"),runtime.allocation("learnlong"))
        with self.assertRaises(Halt):
            candidates(d,"isolateunit")

    def test_stall(self):
        d,r = self.produce("renewlong",[lab.BAD]*4)
        self.assertEqual(d["stop"],"repeated product")
        self.assertEqual(r["status"],"Blocked")
