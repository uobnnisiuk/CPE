"""Offline writing intake checks. Never open a model or publish work."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import Halt, decode, encode
from cpe.studio import inspection, instruments, runtime
from exam_studio import evaluate


class WritingIntake(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="writing", request="Describe the £ prices in pounds.",
                          files={"a.md": "‘Early’ — GBP 30.\n“Open” 8–9…",
                                 "b.md": "Regular admission is GBP 35. See rates.md."})
        self.product = ("Visitors arriving during the early morning session pay only GBP 30 for admission "
                        "to the museum. [a.md]\n"
                        "The regular admission price for a visit outside that early morning session is GBP 35 "
                        "per person. [b.md]")

    def gates(self, product):
        return [check(self.order, product)["verdict"] for check in
                (instruments.incident, inspection.inspect, evaluate)]

    def test_readable_files_keep_all_gates(self):
        raw = encode(self.order)
        self.assertIs(instruments.validate(self.order), self.order)
        self.assertEqual(encode(self.order), raw)
        self.assertEqual(self.gates(self.product), ["Pass", "Pass", "Review"])
        self.assertEqual(self.gates(self.product.replace("GBP 30", "£30")), ["Pass", "Fail", "Review"])
        self.assertEqual(self.gates(self.product.replace("35", "34")), ["Fail"] * 3)

    def test_unreadable_attachment_even_if_optional(self):
        for symbol in ("£", "é", "\t", "\r", "\u200b", "\u202e"):
            with self.subTest(symbol=symbol):
                self.order["files"]["c.md"] = "Other rates " + symbol
                self.assertEqual(inspection.inspect(self.order, self.product)["verdict"], "Pass")
                cited = self.product + "[c.md]"
                self.assertEqual(self.gates(cited), ["Pass", "Inconclusive", "Review"])
                with self.assertRaisesRegex(Halt, "^infrastructure: writing source unavailable to technical QA$"):
                    instruments.validate(self.order)

    def test_existing_scope_and_other_kinds(self):
        self.order["files"]["b.md"] = "Bad\x00file"
        with self.assertRaisesRegex(Halt, "^source scope$"):
            instruments.validate(self.order)
        argument = dict(kind="argument", request="Check the proof.", files={"a.md": "For all n ≥ 1."})
        self.assertIs(instruments.validate(argument), argument)

    def test_e90_stops_before_workspace_or_inference(self):
        raw = (Path(__file__).resolve().parents[1] / "examples/e90/writing.json").read_bytes()
        order = decode(raw)
        self.assertIn("£", order["files"]["quote.md"])
        with (TemporaryDirectory() as tmp, patch.object(runtime, "Plant") as plant,
              patch.object(runtime, "Local") as model):
            with self.assertRaisesRegex(Halt, "^infrastructure: writing source unavailable to technical QA$") as err:
                runtime.produce(Path(tmp), raw, "outline")
            self.assertEqual(err.exception.status, "Blocked")
            plant.assert_not_called()
            model.assert_not_called()
            self.assertFalse(list(Path(tmp).iterdir()))
