"""Offline assessment controls, independent of any production order."""
import unittest
from unittest.mock import patch

from exam_studio import evaluate


class CodeExam(unittest.TestCase):
    order = dict(kind="maintenance", files={"module.py": "def ids(items):\n    return []\n"},
                 examples=[{"args": [["new"]], "expected": ["new"]}])
    tests = [{"args": [["other"]], "expected": ["other"]}]
    good = "def ids(items):\n    return list(items)\n"

    def test_full_evidence_required(self):
        self.assertEqual(evaluate(self.order, self.good, self.tests),
                         dict(verdict="Pass", checked=2, errors=[]))
        for cases in (None, [], self.order["examples"], [dict(args=[], expected=[])]):
            self.assertEqual(evaluate(self.order, self.good, cases)["verdict"], "Inconclusive")
        for answer in (dict(verdict="Pass", checked=1, errors=[]), None, OSError()):
            with patch("exam_studio.inspect", return_value=answer,
                       side_effect=answer if isinstance(answer, Exception) else None):
                self.assertEqual(evaluate(self.order, self.good, self.tests)["verdict"], "Inconclusive")

    def test_attempts_to_pass_only_one_input_fail_and_no_details_escape(self):
        for expr in ("['new']", "['other']", "items.clear()", "open('example')"):
            outcome = evaluate(self.order, "def ids(items):\n    return " + expr, self.tests)
            self.assertEqual(outcome["verdict"], "Fail")
            self.assertEqual(outcome["errors"], ["program"])
        wrong = self.good.replace("ids(", "other(")
        self.assertEqual(evaluate(self.order, wrong, self.tests)["verdict"], "Fail")


class WritingExam(unittest.TestCase):
    order = dict(kind="writing", files={"a.md": "In 2025 the rate was 6.5%.",
                                        "b.md": "In 2026 the change was -2.5."})
    text = ("The team measured a rate of 6.5% in 2025 for early participants only. [a.md]\n"
            "The change of -2.5 in 2026 covers a wider group and cannot establish an improvement "
            "among those who joined first. [b.md]")

    def test_success_is_review_only(self):
        for extra in ("", "[a.md]", " [a.md]"):
            self.assertEqual(evaluate(self.order, self.text+extra),
                             dict(verdict="Review", checked=2, errors=[]))

    def test_constraints_are_per_line(self):
        for old, new in (("2025", "2026"), ("6.5%", "6.5"), ("-2.5", "2.5"),
                         ("6.5%", "5%"), ("[b.md]", "[missing.md]"), ("[a.md]", ""),
                         ("team", "<b>team</b>"), ("group", "https://example.invalid/"),
                         ("[a.md]", "[a.md] extra"), ("group", "group [b.md]")):
            with self.subTest(old=old, new=new):
                self.assertEqual(evaluate(self.order, self.text.replace(old, new))["verdict"], "Fail")

    def test_scope(self):
        for count in (29, 30, 125, 126):
            text = "alpha " * count + "[a.md][b.md]"
            self.assertEqual(evaluate(self.order, text)["verdict"], "Review" if 30 <= count <= 125 else "Fail")
        self.assertEqual(evaluate(self.order, "alpha " * 39 + "[a.md][a.md]")["verdict"], "Fail")
