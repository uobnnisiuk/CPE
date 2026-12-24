"""Scripted guard and routing tests. These calls do not contribute to the benchmark."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cpe.generative.llama import Local
from cpe.plant import Guard, Ledger, Plant, decode, encode, read, version
from cpe.studio import adaptive, experience, runtime, session


ORDER = dict(kind="argument", request="Discuss the arithmetic. Check the statement.",
             files={"a.md":"One statement."})
DRAFT = "The two contributions have size one and one. Their sum is two in this example."
PLAN = dict(quote="Check the statement", intent="attempt a refutation", op="compare",
            input="1+1=2", prediction="")
CHOICE = dict(action="PATCH", instruction="Resolve the missing condition.", coverage="Missing justification")
LEFT = dict(calls=3, tools=3, output=1600, tokens=12288)


class Adaptive(TestCase):
    def test_anchor(self):
        self.assertEqual(adaptive.anchor(ORDER, PLAN)["offset"], ORDER["request"].index("Check"))
        for wrong in ["One statement.", "Check", "Check other statements."]:
            self.assertIsNone(adaptive.anchor(ORDER, dict(PLAN, quote=wrong)))
        card = experience.recall(False)
        prompt = adaptive.audit_request(ORDER, DRAFT, session.brief, card)
        self.assertIsNone(session.parse(json.dumps(dict(PLAN, op="submit")), prompt))
        self.assertIsNone(session.parse(json.dumps(dict(PLAN, op="experiment")), prompt))
        self.assertTrue(adaptive.can_audit(LEFT, 2))
        for key in LEFT:
            self.assertFalse(adaptive.can_audit({**LEFT, key:LEFT[key]-1}, 2))
        self.assertFalse(adaptive.can_audit(LEFT, 1))

    def test_observation_scope(self):
        ws = session.Notebook()
        trial = dict(PLAN, input="def trial(): return 7", op="experiment", prediction="7")
        row = ws.observe(ORDER, trial, dict(status="prediction matched on one example"), "", True)
        self.assertEqual(row["visible"], {})
        self.assertNotIn(trial["intent"], ws.context())
        self.assertTrue(adaptive.needs_reader(ws, LEFT, 1))
        info = dict(PLAN, input="n1", op="read")
        ws.observe(ORDER, info, dict(status="unknown item"), "", True)
        row = ws.observe(ORDER, info, dict(status="read", content="memo"), "", True)
        self.assertEqual(row["scope"], "working copy")
        self.assertIsNone(row["prior_result"])
        self.assertEqual(row["repeat_of"], 1)
        self.assertEqual(row["visible"]["observed"]["content"], "memo")
        self.assertFalse(adaptive.needs_reader(ws, LEFT, 3))
        code = dict(ORDER, kind="maintenance", examples=[], files={"module.py":"def f(a): return a"})
        row = ws.observe(code, dict(PLAN, op="test", input="[1]", prediction="[1]"),
                         dict(status="prediction matched on one example"), "", True)
        packet, msg = adaptive.counsel(code, DRAFT, experience.recall(True), adaptive.anchor(code, PLAN),
                                       row, session.brief)
        self.assertEqual(packet["observation"]["model_prediction"], "[1]")
        self.assertNotIn("Keep under 180", msg["text"])
        row["visible"]["observed"]["data"] = "a"*3000
        packet, msg = adaptive.counsel(code, DRAFT, experience.recall(True), adaptive.anchor(code, PLAN),
                                       row, session.brief)
        self.assertIsNone(packet["observation"])
        self.assertNotIn("a"*300, msg["text"])

    def test_no_decision_rights(self):
        for bad in [dict(CHOICE, action="Deliver"), dict(CHOICE, coverage=""),
                    dict(CHOICE, instruction="<|action"), dict(CHOICE, gate="pass"), None, []]:
            self.assertIsNone(adaptive.route(json.dumps(bad)))
        self.assertEqual(adaptive.route(json.dumps(CHOICE)), CHOICE)

    def execute(self, plan, decision, *revision):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            plant = Plant(root)
            (root/"input.json").write_bytes(encode(ORDER))
            pins = runtime.Sources(root)
            db = Ledger(plant, "job")
            model = Local("q40")
            messages = []
            seq = iter([json.dumps(dict(op="draft", input="", prediction="", intent="write")),
                        DRAFT, json.dumps(plan), json.dumps(decision), *revision])

            def generate(message, limit, seed, timeout):
                messages.append(message["text"])
                return dict(text=next(seq), input=100, output=20, seed=seed, limit=False,
                            prompt=version(model.prompt(message)))
            with patch.object(model, "count", return_value=100), patch.object(model, "generate", generate):
                cell = runtime.Studio(Guard(db, pins), model, "adaptive")
                stats = runtime.execute(cell, ORDER)
            db.seal()
            self.assertEqual(stats, runtime.replay_at(db.path, pins, ORDER, "adaptive"))
            self.assertEqual(stats["status"], "Review")
            self.assertFalse((db.path/"permit.json").exists())
            return decode(read(db.path/"g3.json"))["material"], messages, stats

    def test_keep_and_reject(self):
        result, _, usage = self.execute(dict(PLAN, quote="nonexistent requirement"), dict(CHOICE, action="KEEP"))
        self.assertEqual(usage["rejected"], 1)
        self.assertEqual(usage["tools"], 2)
        self.assertEqual(result["terminal"], "KEEP")
        self.assertIsNone(result["challenge"]["packet"]["observation"])
        result, _, usage = self.execute(PLAN, dict(CHOICE, action="PASS"))
        self.assertEqual(usage["rejected"], 1)
        self.assertEqual(result["terminal"], "no usable advice")
        self.assertEqual(result["challenge"]["packet"]["scope"], "arithmetic only")

    def test_repair_and_rethink(self):
        for action in ("RETHINK", "PATCH"):
            result, prompts, usage = self.execute(PLAN, dict(CHOICE, action=action), "bad")
            self.assertEqual(DRAFT in prompts[-1], action == "PATCH")
            self.assertEqual(result["terminal"], "restore after regression")
            self.assertEqual(usage["tools"], 5)
            self.assertEqual([v["check"]["verdict"] for v in result["workspace"]["versions"]],
                             ["Pass","Fail","Pass"])
        result, _, usage = self.execute(PLAN, CHOICE, "")
        self.assertEqual(result["terminal"], "restore after unusable proposal")
        self.assertEqual(result["first"], result["current"])
        self.assertEqual(usage["tools"], 4)
