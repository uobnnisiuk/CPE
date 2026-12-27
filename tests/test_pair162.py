import json
import unittest
import test_e107 as lab
from test_construct import events
from cpe.studio import runtime


class Pair(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_same_challenge_hidden_samples(self):
        plan = json.dumps(dict(change=[3],prediction="different result",scope="local"))
        messages, samples = [], []
        for mode in ("planonly","observedpair"):
            d,r = self.produce(mode,[lab.BAD,plan,"    return 1","    return 2*size(xs)"])
            self.assertEqual(r["status"],"Review")
            self.assertEqual(r["tools"],8)
            messages.append(self.messages)
            samples.append(events(d,"intervention-result"))
        self.assertEqual(samples[0],samples[1])
        self.assertEqual(len(samples[0][0]["report"]["runs"]),4)
        self.assertEqual(messages[0][:2],messages[1][:2])
        self.assertNotIn("choose edit", messages[0][1])
        for i in (2,3):
            self.assertNotIn('"observed":',messages[0][i])
            self.assertIn('"observed":',messages[1][i])
            self.assertIn('different result',messages[0][i])

    def test_same_limits_and_early_stop(self):
        self.assertEqual(runtime.allocation("planonly"),runtime.allocation("observedpair"))
        for mode in ("planonly","observedpair"):
            _,r = self.produce(mode,[lab.GOOD])
            self.assertEqual((r["calls"],r["status"]),(1,"Review"))
