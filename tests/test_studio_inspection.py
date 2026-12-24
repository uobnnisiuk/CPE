"""Synthetic technical controls. No evaluation cohort or model inference."""
import unittest
from unittest.mock import patch

from cpe.studio.inspection import inspect


class WritingQA(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="writing", files={
            "a.md": "Area increased by +3.7% across the test plot.",
            "b-1.md": "The change was -2.4 in the second year. Totals include 1,205 plants."})
        self.a = "Across the test plot, area increased by +3.7% at the time of the field visit."
        self.b = "The second year’s records show a change of -2.4 in a series covering 1,205 plants."

    def test_one_or_multiple_inline_sources(self):
        for citations in ("[a.md][b-1.md]", "[a.md]  [b-1.md]"):
            self.assertEqual(inspect(self.order, f"{self.a} [a.md]\n\n{self.b} {citations}"),
                             dict(verdict="Pass", errors=[], checked=2))

    def test_word_bounds_exclude_citations(self):
        for n, expected in ((29, "Fail"), (30, "Pass"), (125, "Pass"), (126, "Fail")):
            product = "tree " * n + "[a.md] [b-1.md]"
            self.assertEqual(inspect(self.order, product)["verdict"], expected)

    def test_numeric_sign_units_precision_and_line_scope(self):
        for value in ("3.7%", "-3.7%", "+3.7", "+3.70%", "+3%", "+13.7%", "-2.4", "1,205"):
            changed = self.a.replace("+3.7%", value)
            self.assertEqual(inspect(self.order, f"{changed} [a.md]\n{self.b} [b-1.md]")["verdict"],
                             "Fail", value)

    def test_reject_markup_missing_refs_and_nonprinting_text(self):
        for tail in ("", "[missing.md]", "[../a.md]", "[a.md] trailing", "[a.md].", "![a.md]",
                     "[a.md](link)", "[a.md] [b-1.md] more [a.md]",
                     "http://link [a.md]", "example.org [a.md]", "<br> [a.md]",
                     "&lt; [a.md]", "\u202e [a.md]", "\u200b [a.md]", "\x00 [a.md]", "２ [a.md]"):
            with self.subTest(tail=tail):
                self.assertEqual(inspect(self.order, f"{self.a} {tail}\n{self.b} [b-1.md]")["verdict"],
                                 "Fail")
        self.assertEqual(inspect(self.order, f"{self.a} [a.md]\n{self.a} [a.md]")["verdict"], "Fail")

    def test_malformed_orders_cannot_pass(self):
        for order in (None, {}, {"files": []}, dict(kind="other", files={}),
                      dict(kind="writing", files={"a.md": 1, "b-1.md": "ok"})):
            self.assertNotEqual(inspect(order, "tree " * 40 + "[a.md][b-1.md]")["verdict"], "Pass")


class MaintenanceQA(unittest.TestCase):
    def setUp(self):
        self.original = "def first(items):\n    return items[0]\n"
        self.candidate = "def first(items):\n    return items[0] if items else None\n"
        self.order = dict(kind="maintenance", files={"module.py": self.original},
                          examples=[dict(args=[[]], expected=None),
                                    dict(args=[["secret"]], expected="secret")])

    def test_worker_checks_interface_behavior_and_no_side_effects(self):
        self.assertEqual(inspect(self.order, self.candidate),
                         dict(verdict="Pass", checked=2, errors=[]))
        for invalid in (self.original, "import os\n" + self.candidate,
                        self.candidate.replace("first", "last"),
                        self.candidate.replace("items[0]", "items.pop()"),
                        "def first(items): return None", self.candidate+"def extra(): pass"):
            row = inspect(self.order, invalid)
            self.assertEqual(row["verdict"], "Fail")
            self.assertNotIn("secret", repr(row))

    @patch("cpe.studio.inspection.equipment.inspect")
    def test_invalid_intake_stays_outside_worker(self, worker):
        for original in ("def broken", "def first(a,b): pass", "def first(a=1): pass",
                         self.original*2, "print('secret')\n"+self.original):
            order = dict(self.order, files={"module.py": original})
            self.assertEqual(inspect(order, self.candidate)["verdict"], "Inconclusive")
        for tests in (None, [], [{}], [dict(args=[], expected=None)]):
            self.assertEqual(inspect(dict(self.order, examples=tests), self.candidate)["verdict"],
                             "Inconclusive")
        worker.assert_not_called()

    @patch("cpe.studio.inspection.equipment.inspect")
    def test_cannot_promote_invalid_receipt(self, worker):
        for value in (None, {}, dict(verdict="Pass", checked=True, errors=[]),
                      dict(verdict="Pass", checked=1, errors=[]),
                      dict(verdict="Pass", checked=2, errors=["secret"])):
            worker.return_value = value
            self.assertEqual(inspect(self.order, self.candidate)["verdict"], "Inconclusive")
        worker.side_effect = OSError("secret")
        row = inspect(self.order, self.candidate)
        self.assertEqual(row["verdict"], "Inconclusive")
        self.assertNotIn("secret", repr(row))
