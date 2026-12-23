from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cpe import methods
from cpe.learn_documents import collect, propose
from cpe.plant import Halt, encode, version


class AllocationFitTests(unittest.TestCase):
    def test_all_slots_of_held_order_excluded(self):
        # Each tag appears in three orders twice. The two remaining orders cannot certify it.
        trials = [((i, slot, {"f": 17}, True, True), ["a" if i < 3 else "b"])
                  for i in range(6) for slot in range(2)]
        scores = methods.compete("scope", ("f",), trials, ["1"*64])
        self.assertEqual(methods.select(scores), [3, 0])
        for score in scores:
            self.assertEqual(score["correct"], 12 if score["minima"][0] else 0)
        with self.assertRaises(Halt):
            methods.select(scores[:-1])
        scores[-1]["utility"] += 1
        with self.assertRaises(Halt):
            methods.select(scores)

    def test_decline_when_every_method_harms_and_no_evidence(self):
        trials = [((i, 0, {"f": 15}, i > 0, True), ["same"]) for i in range(6)]
        scores = methods.compete("scope", ("f",), trials, ["2"*64])
        self.assertEqual(methods.select(scores), [0, 0])
        with self.assertRaises(Halt):
            methods.compete("scope", ("f",), trials[:4], ["2"*64])

    def test_installation_requires_approved_paired_observations(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = root/"inventory"
            batch.write_bytes(encode([{}]*5))
            with self.assertRaisesRegex(Halt, "unapproved batch"):
                propose(batch, version([]), root/"candidate")
            with self.assertRaisesRegex(Halt, "experience contract"):
                propose(batch, version([{}]*5), root/"candidate")
            with self.assertRaises(Halt):
                list(collect([], root))
            self.assertFalse((root/"candidate").exists())
