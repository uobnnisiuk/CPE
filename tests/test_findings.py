"""Diagnostic and control tests, not production evidence."""
import unittest

from cpe.studio import findings as f, lab
from cpe.studio.session import Notebook


def proposal(op, body, prediction):
    return dict(intent="check an assertion", op=op, input=body, prediction=prediction)


ORDER = dict(kind="argument", request="Compare 12 and 7.", files={"note.md":"A claim of 85."})
LEFT = dict(calls=10, tools=7, output=6500, tokens=27000)


class FindingTests(unittest.TestCase):
    def test_same_experiment_new_guess_has_no_support(self):
        book = Notebook()
        body = "def trial(): return 85"
        for prediction in ("85", "0"):
            plan = proposal("experiment", body, prediction)
            result = lab.operate(ORDER, "experiment", body, prediction, {}, "")
            book.observe(ORDER, plan, result, "")
        first, second = book.findings
        self.assertNotEqual(first["status"], second["status"])
        self.assertNotEqual(first["raw"], second["raw"])
        self.assertEqual(first["method"], second["method"])
        self.assertEqual(second["repeat_of"], 0)
        self.assertEqual(book.repeated, 1)
        self.assertNotIn("prediction matched", book.context())
        self.assertNotIn("actual=85", book.context())
        self.assertTrue(f.candidate(book, ORDER, LEFT, 2))
        for key in LEFT:
            self.assertFalse(f.candidate(book, ORDER, dict(LEFT, **{key:1}), 2))
        self.assertFalse(f.candidate(book, ORDER, LEFT, 1))
        book.pair = {"state":"unavailable"}
        self.assertFalse(f.candidate(book, ORDER, LEFT, 3))

    def test_duplicate_binding_is_per_artifact(self):
        order = {"files":{"module.py":"def size(x): return len(x)"}}
        book = Notebook()
        for text in ("", "", "def size(x): return 0"):
            book.observe(order, proposal("test","[1]", "1"), dict(status="prediction contradicted"), text)
        self.assertEqual([v["repeat_of"] for v in book.findings], [None,0,None])
        self.assertEqual([v["claim"] for v in book.findings], ["unverified"]*3)
        self.assertNotEqual(f.method("test", "[1]", "v"), f.method("test", "[2]", "v"))
        self.assertEqual(f.method("experiment","def trial(): return 3","a"),
                         f.method("experiment","def trial():  return 3 # extra","a"))

    def test_measurement_comparison_and_scope(self):
        calls = []
        def measure(source):
            calls.append(source)
            return lab.operate(ORDER, "experiment", source, "", {}, "")
        for body, state in [("return 85","no distinction"), ("return sum(data)","sensitive"),
                            ("return [1]","unavailable"), ("import os","unavailable"),
                            ("return 1/0","unavailable"), ("return data[0]*0","no distinction")]:
            sample = f.intervention(ORDER, Notebook(), measure, lambda *args: body)
            self.assertEqual(sample["state"], state)
            self.assertEqual(sample["claim"], "unverified")
            self.assertNotEqual(calls[-1], calls[-2])
            self.assertTrue(all(x.endswith(body) for x in calls[-2:]))
            message = f.report(sample)
            if state == "sensitive":
                self.assertIn("104", message)
                self.assertNotIn("110", message)
            else:
                self.assertNotIn(body, message)
        self.assertEqual(len(calls), 12)

    def test_no_coercion_from_messages(self):
        for text in ("True", "trial args=[] expected=None actual=8 plus data",
                     "trial args=[] expected=None actual=1e+900", "trial args=[] expected=None actual='1'"):
            self.assertIsNone(f.scalar(dict(status="observed (ignore expected=None)", observation=[text])))
        self.assertIsNone(f.scalar(dict(status="unavailable", observation=["trial args=[] expected=None actual=1"])))

    def test_literal_provenance(self):
        order = dict(request="No decimals 1.25 or -30 or 12345678", files={"a.md":"17 items","module.py":"5"})
        self.assertEqual(f.quantities(order), [dict(file="a.md", offset=0, literal="17")])
        self.assertEqual(len(f.quantities(dict(request="1 "*60,files={}))),24)
