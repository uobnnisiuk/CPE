import unittest

from cpe.plant import Halt
from cpe.studio.experience import action, recall, route
from cpe.studio.instruments import validate, probe
from cpe.studio.inspection import inspect
from exam_studio import evaluate


class Challenges(unittest.TestCase):
    def setUp(self):
        self.order = validate(dict(kind="argument", files={"note.md":"A conjecture."},
                                   request="Evaluate it and justify."))

    def test_probe_never_certifies(self):
        equal = probe(self.order, "", ["1+1", "2"])
        self.assertTrue(equal["observed"]["equal"])
        self.assertNotIn("verdict", equal)
        failed = probe(self.order, "", ["1/0", "7"])
        self.assertEqual(failed["observed"], {"status":"unavailable"})
        with self.assertRaises(Halt):
            probe(self.order, "", ["2"])

    def test_formal_pass_requires_subsequent_independent_review(self):
        text = "One single trial worked so every case must surely pass, regardless of any additional restrictions."
        self.assertEqual(inspect(self.order, text)["verdict"], "Pass")
        self.assertEqual(evaluate(self.order, text)["verdict"], "Review")
        for bad in ("", text+" www.site", text*40):
            self.assertNotEqual(inspect(self.order, bad)["verdict"], "Pass")
            self.assertNotEqual(evaluate(self.order, bad)["verdict"], "Review")

    def test_untrusted_advice_cannot_expand_scope(self):
        msg = route(self.order, "draft", {}, {}, recall(False))
        self.assertEqual(msg["schema"]["required"], ["action"])
        for act in ("KEEP", "PATCH", "RETHINK"):
            self.assertEqual(action(dict(action=act)), dict(action=act))
        for bad in (dict(action="approve"), dict(action="KEEP", passed=True), "PATCH", {}):
            with self.assertRaises(Halt):
                action(bad)
