"""Unanswered inputs can separate candidates, never label them."""
import unittest

from cpe.generative import clarify, hypotheses
from cpe.plant import Halt, decode, read
from test_synthesis import ORDER


class Diverse(unittest.TestCase):
    def test_preserve_different_predictions(self):
        order = decode(read(ORDER))
        pool = [[[1, 2]], [[2, 1]], [[2, -2, 5]], [[-4, -2, 0]]]
        inquiry = clarify.issue(order, pool, "diverse")
        for field, options in inquiry["candidates"].items():
            def evaluate(args):
                return tuple(clarify.vector(term, order["interface"], args) for term in options)

            for test in order["interface"]["tests"]:
                self.assertEqual(evaluate(test["args"]), (test["expected"][field],)*len(options))
            predictions = list(zip(*(evaluate(args) for args in pool)))
            self.assertEqual(len(predictions), len(set(predictions)))
        self.assertEqual(inquiry["index"], inquiry["scores"].index(max(inquiry["scores"])))
        self.assertGreater(max(inquiry["scores"]), 0)
        self.assertTrue({"max(values)", "sum(values)"} <= set(inquiry["candidates"]["total"]))

    def test_refuse_labels_and_overflow(self):
        order = decode(read(ORDER))
        with self.assertRaises(Halt):
            clarify.issue(order, [order["interface"]["tests"][0]], "diverse")
        with self.assertRaises(Halt):
            hypotheses.search(order["interface"], ["total"], {}, probes=[[[0]]]*33)
