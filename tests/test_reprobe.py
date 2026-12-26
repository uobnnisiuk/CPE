from copy import deepcopy
import unittest

import test_e107 as lab
from test_construct import events


class SharedContract(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_direct(self):
        data,r = self.produce("reprobe",[lab.GOOD])
        self.assertEqual(r["calls"],1)
        self.assertFalse(events(data,"situation"))

    def test_measure(self):
        data,r = self.produce("reprobe",[lab.BAD,"    return 2*size(xs)"])
        self.assertEqual(r["status"],"Review")
        samples = events(data,"situation")[0]["failed"]["actual"]
        self.assertEqual([(e["function"],e["value"],e["expected"]) for e in samples],
                         [("twice",2,4),("size",2,2)])
        self.assertNotIn("1*size",self.messages[1])
        self.assertEqual(data["attempts"][0]["sources"]["size"],data["attempts"][1]["sources"]["size"])

    def test_disjoint_inputs(self):
        order = deepcopy(lab.ORDER)
        order["api"][0]["tests"][0]["args"]=[[5,6]]
        data,r = self.produce("reprobe",[lab.BAD,"    return 2*size(xs)"],order)
        self.assertEqual(len(events(data,"measurement")),1)

    def test_no_measurement_before_layout(self):
        data,r = self.produce("reprobe",["invalid",lab.GOOD])
        self.assertEqual(r["status"],"Review")
        self.assertFalse(events(data,"measurement"))

    def test_declined_change_does_not_supply_observation(self):
        data,r = self.produce("reprobe",[lab.BAD,"    return 4\ndef size(xs): return 99",
                                         "    return 0",lab.GOOD])
        self.assertEqual(r["status"],"Review")
        cases = sorted(events(data,"situation"),key=lambda v:v["proposed"])
        self.assertEqual(cases[1]["selected"],1)
        self.assertEqual(cases[1]["failed"]["actual"][0]["value"],2)
        self.assertEqual(data["attempts"][-1]["plan"]["target"],"all")
