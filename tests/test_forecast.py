"""Mechanism checks only. Predictions never serve as test oracles."""
import json
from unittest import TestCase

from cpe.plant import version
from cpe.studio import experience, forecast, lab, session


ORDER = dict(kind="maintenance", request="Preserve empty items.", files={
    "module.py":"def join_items(xs): return [x for x in xs if x]",
    "issue.md":"An empty item is a valid entry."},
    examples=[dict(args=[[""]], expected=[""])])
PLAN = dict(source="issue.md", risk="omitted entries", sample=["a",""], prediction="do not use me as an oracle")
DRAFT = "def join_items(xs): return xs[:]"
CARD = experience.recall(True)
LEFT = dict(calls=5, tools=4, tokens=18000, output=2500)


class Forecast(TestCase):
    def test_reserve_and_proposal(self):
        self.assertTrue(forecast.room(ORDER, LEFT, 2))
        self.assertFalse(forecast.room(ORDER, dict(LEFT, tools=3), 2))
        self.assertFalse(forecast.room(ORDER, LEFT, 1))
        self.assertFalse(forecast.room(ORDER, dict(LEFT, output=1800), 2))
        self.assertEqual(forecast.proposal(json.dumps(PLAN), ORDER)["op"], "test")
        for bad in [None, {}, dict(PLAN, source="n1"), dict(PLAN, prediction="<|new"),
                    dict(PLAN, sample=[["a"]]), dict(PLAN, sample=[""]), dict(PLAN, sample=[1]),
                    dict(PLAN, sample=["a"]*31), dict(PLAN, op="submit")]:
            self.assertIsNone(forecast.proposal(json.dumps(bad), ORDER))

    def test_blinded_and_bound(self):
        ws = session.Notebook()
        ws.save(DRAFT, {"verdict":"Pass"})
        ws.remember("n", "HIDDEN")
        calls = []

        def infer(node, role, msg, cap):
            self.assertFalse(calls)
            self.assertNotIn(DRAFT, msg["text"])
            self.assertNotIn("HIDDEN", msg["text"])
            self.assertIn(ORDER["files"]["module.py"], msg["text"])
            self.assertEqual(role, "L3")
            return json.dumps(PLAN)

        def measure(op, body, code):
            calls.append(code)
            return lab.operate(ORDER, op, body, "", ws.shelf, code)

        record = forecast.investigate(ORDER, CARD, ws, infer, measure)
        self.assertEqual(calls, ["", DRAFT])
        packet, msg = forecast.decide(ORDER, DRAFT, record, ws.findings, session.brief)
        self.assertEqual(len(packet["measured"]), 2)
        self.assertNotIn(PLAN["prediction"], json.dumps(packet["measured"]))
        self.assertIn(PLAN["prediction"], msg["text"])
        self.assertIn(DRAFT, msg["text"])
        self.assertNotIn("HIDDEN", msg["text"])
        self.assertEqual([r["target"] for r in record["comparisons"]],
                         [version(ORDER["files"]["module.py"]), version(DRAFT)])
        self.assertEqual([r["repeat_of"] for r in ws.findings], [None,None])
        self.assertNotEqual(packet["measured"][0]["observed"]["observation"],
                            packet["measured"][1]["observed"]["observation"])

    def test_mismatched_and_missing(self):
        ws = session.Notebook()
        ws.save(DRAFT, {"verdict":"Pass"})
        for output in ["{}", json.dumps(PLAN)]:
            record = forecast.investigate(ORDER, CARD, ws, lambda *a: output,
                                          lambda *a: dict(status="unavailable"))
            packet, _ = forecast.decide(ORDER, DRAFT, record, ws.findings, session.brief)
            self.assertEqual(packet, dict(hypothesis=None, measured=[]))
        self.assertEqual(len(ws.findings), 2)

    def test_query_and_arithmetic(self):
        for kind, fields, op in [("writing", {"query":"entry"}, "search"),
                                 ("argument", {"left":"1/3", "right":"2/6"}, "compare")]:
            order = dict(kind=kind, request="Confirm this.", files={"issue.md":"The entry."})
            plan = dict(source="request", risk="unsupported", prediction="hypothesis", **fields)
            p = forecast.proposal(json.dumps(plan), order)
            self.assertEqual(p["op"], op)
            observed = lab.operate(order, p["op"], p["input"], "", {}, "")
            self.assertIn(observed["status"], ("ok", "matches"))
            self.assertIsNone(forecast.proposal(json.dumps(dict(plan,left="x=1")), order))
