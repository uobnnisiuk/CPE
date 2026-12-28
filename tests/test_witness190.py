"""Contracts for the paired software experiment, without any study orders."""
import json
import unittest

import test_e107 as lab
from test_construct import events
from cpe.studio import runtime


class Witness(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_same_draft_and_early_stop(self):
        for mode in ("baseunita","basewitnessa","basewitnessb","baseunitb"):
            data,r = self.produce(mode,[lab.GOOD])
            self.assertEqual(r["calls"],1)
            self.assertFalse(events(data,"intervention"))
            self.assertEqual(runtime.allocation(mode)["calls"],5)
        self.assertEqual(runtime.allocation("baseunit")["calls"],3)

    def test_original_only_and_measured(self):
        plan = json.dumps(dict(change=[3],prediction="different result",scope="local"))
        d,r = self.produce("basewitnessa",[lab.BAD,plan,lab.GOOD])
        self.assertNotIn("1*size",self.messages[1])
        self.assertNotIn("Selected code",self.messages[1])
        self.assertIn('"observed":',self.messages[2])
        self.assertIn("different result",self.messages[2])
        self.assertEqual(len(events(d,"measurement")),4)
        self.assertEqual((r["calls"],r["status"]),(3,"Review"))

    def test_failed_measurement_does_not_block_repair(self):
        same = json.dumps(dict(change=[1,2],prediction="same",scope="rebuild"))
        d,r = self.produce("basewitnessb",[lab.BAD,same,"    return 2*size(xs)"])
        self.assertFalse(events(d,"measurement"))
        self.assertNotIn('"observed":',self.messages[2])
        self.assertEqual((r["calls"],r["status"]),(3,"Review"))
