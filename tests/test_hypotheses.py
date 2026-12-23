"""The search bank can propose several explanations but cannot release any."""
import unittest

from cpe.generative import hypotheses as h, dataflow
from cpe.plant import Halt, decode, read
from test_synthesis import ORDER


class Possibilities(unittest.TestCase):
    def test_indistinguishable_and_abstention(self):
        api = decode(read(ORDER))["interface"]
        result = h.search(api, ["total"], {})
        choices = result["options"]["total"]
        self.assertIn("max(values)", choices)
        self.assertIn("sum(values)", choices)
        self.assertLessEqual(result["transitions"], h.BUDGET)
        for choice in ({"total": -1}, {"total": False}, {"total": len(choices)},
                       {"size": 0, "total": 0}, {}):
            with self.assertRaises(Halt):
                h.choose(result, choice)

    def test_no_literal_lookup(self):
        order = decode(read(ORDER))
        api = order["interface"]
        api["tests"][0]["expected"]["total"] = 8971357
        options = h.search(api, ["total"], {})
        self.assertFalse(options["options"]["total"])
        with self.assertRaises(Halt):
            h.decision(order, options, "no fit")

    def test_device_rights(self):
        self.assertFalse(h.DEVICE.accepts(h.SEARCH, "L1", 0, 1))
        self.assertFalse(h.DEVICE.accepts(h.SEARCH, "L3", 1, 1))
        self.assertFalse(h.DEVICE.accepts(dataflow.LOWER, "L3", 0, 1))
