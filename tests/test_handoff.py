"""The clean writing view is revocable advice. G1 always retains the source."""
from unittest import TestCase

from cpe.plant import version
from cpe.studio import handoff, session

ORIGINAL = "def keep(lines):\n    return lines[::-1]\n"
ORDER = dict(kind="maintenance", files={"module.py": ORIGINAL, "policy.md": "Leave empty entries."},
             examples=[dict(args=[["a", "b"]], expected=["a", "b"])], request="Keep the input order.")
LEFT = dict(calls=7, tools=4, output=5000, tokens=13000)


class Handoff(TestCase):
    def test_evidence_and_limits(self):
        ws = session.Workspace()
        self.assertIsNone(handoff.cause(ORDER, ws, LEFT, 2))
        ws.save(ORIGINAL, {"verdict":"Fail"})
        self.assertEqual(handoff.cause(ORDER, ws, LEFT, 1), "returned source unchanged")
        for field in LEFT:
            self.assertIsNone(handoff.cause(ORDER, ws, dict(LEFT, **{field:1}), 2))
        self.assertIsNone(handoff.cause(ORDER, ws, LEFT, 0))
        ws.save(ORIGINAL, {"verdict":"Pass"})
        self.assertIsNone(handoff.cause(ORDER, ws, LEFT, 3))

    def test_stalled_experiment(self):
        ws = session.Workspace()
        for i in range(2):
            ws.record("read", {"input":"log.md","intent":str(i)}, {"status":"read"})
        prose = dict(kind="argument", request="Explain this.", files={"log.md":"Source"})
        self.assertEqual(handoff.cause(prose, ws, LEFT, 1), "same action and result")
        self.assertEqual(handoff.writer_view(prose), prose)

    def test_two_views_one_contract(self):
        v = version(ORDER)
        reader = handoff.analyze(ORDER, session.Workspace(), "stalled")["text"]
        writer = handoff.compose(ORDER, session.brief, "try a different design", None)["text"]
        self.assertIn(ORIGINAL, reader)
        self.assertNotIn(ORIGINAL, writer)
        for prompt in (reader, writer):
            self.assertIn("def keep(lines):", prompt)
            self.assertIn("Leave empty entries.", prompt)
            self.assertIn(ORDER["request"], prompt)
            self.assertIn('"expected":["a","b"]', prompt)
        self.assertEqual(v, version(ORDER))
