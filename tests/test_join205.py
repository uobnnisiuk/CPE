import unittest

import test_e107 as lab
from cpe.studio import runtime
from test_construct import events
from test_emission202 import ORDER
from test_pool203 import BASE


class Join(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_disturbance(self):
        d,r = self.produce("basejoina",[lab.GOOD])
        self.assertEqual(r["status"],"Review")
        self.assertEqual(len(d["attempts"]),1)
        self.assertFalse(events(d,"salvage"))
        self.assertEqual(runtime.allocation("basejoina"),runtime.allocation("baseunita"))

    def test_same_history_and_rescue(self):
        donor = ("def sums(xs): return [sum(xs[:i+1]) for i in range(len(xs))]\n"
                 "def indices(xs): return []")
        responses = [BASE,"def sums(xs): return []","def sums(xs): return []",donor,donor]
        control,unit = self.produce("baseunita",responses,ORDER)
        messages = self.messages
        d,r = self.produce("basejoina",responses,ORDER)
        self.assertEqual(messages,self.messages)
        self.assertEqual(control["attempts"],d["attempts"][:5])
        self.assertEqual((unit["calls"],r["calls"]),(5,5))
        self.assertEqual(len(d["attempts"]),6)
        self.assertEqual(r["status"],"Review")
        plan, = events(d,"salvage")
        self.assertEqual(plan["edit"]["kind"],"transfer")
        self.assertIn(plan["inputs"][1],(4,5))
        self.assertEqual(d["attempts"][-1]["units"]["indices"],d["attempts"][0]["units"]["indices"])

    def test_strict_retention_and_stop(self):
        other = BASE.replace("return []","tmp = []\n    tmp.append(0)\n    return []").replace(
                "def sums(xs): tmp","def sums(xs):\n    tmp")
        d,r = self.produce("basejoinb",[other]*5,ORDER)
        self.assertEqual(r["calls"],5)
        self.assertTrue(events(d,"salvage"))
        self.assertLessEqual(len(d["attempts"]),8)
        self.assertLessEqual(d["attempts"][-1]["selected"],5)
