"""Control-only checks. Scripted messages in this file are never production evidence."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cpe.generative.llama import Local
from cpe.plant import Guard, Halt, Ledger, Plant, decode, encode, read, version
from cpe.studio import instruments, lab, runtime, session


QUESTION = dict(kind="argument", request="Discuss the arithmetic.",
                files={"a.md": "An estimate. Related details.", "b.md": "Some details."})
ANSWER = "Take one unit and add one unit to it. The result is two units in total."


def action(op, body="", hypothesis="first"):
    return dict(op=op, input=body, prediction="", intent=hypothesis)


class Workbench(TestCase):
    def test_read_scope_and_recall(self):
        shelf = {"n1": "memo"}
        def look(op, body):
            return lab.operate(QUESTION, op, body, "", shelf, "")
        self.assertEqual(look("read", "n1")["content"], "memo")
        self.assertEqual(look("read", "b.md")["content"], "Some details.")
        self.assertEqual(look("read", "../b.md"), {"status": "unknown item"})
        self.assertEqual(look("search", "details")["passages"][0]["part"], 2)
        self.assertEqual(look("search", "unknown")["status"], "no matches")
        self.assertTrue(look("compare", "1/3+1/3=2/3")["equal"])
        self.assertEqual(look("compare", "10**500=1")["status"], "unavailable")
        for op in ("release", "write", "approve", "test"):
            self.assertEqual(look(op, "n1"), {"status": "denied"})
        self.assertEqual(shelf, {"n1": "memo"})

    def test_experiment_is_not_a_gate(self):
        def run(body, expectation):
            return lab.operate(QUESTION, "experiment", "def trial():\n    "+body, expectation, {}, "")
        self.assertEqual(run("return sum(range(5))", "10")["status"], "prediction matched on one example")
        self.assertIn("actual=10", run("return sum(range(5))", "0")["observation"][0])
        self.assertNotIn("verdict", run("return True", "true"))
        self.assertEqual(run("return 1", "bad")["status"], "unusable experiment")
        for body in ("import os", "return open('readme')", "return globals()"):
            self.assertEqual(run(body, "")["status"], "unavailable")

    def test_boundaries(self):
        code = dict(QUESTION, kind="maintenance", examples=[], request="Keep under 180 tokens. As quoted.")
        self.assertEqual(session.brief(code).count("Keep under 180 tokens."), 1)
        self.assertEqual(session.brief(QUESTION), instruments.brief(QUESTION))
        self.assertNotIn("submit", lab.actions(code, None, False))
        message = session.request(QUESTION, session.Workspace(), {}, False)
        self.assertEqual(session.parse(json.dumps(action("note")), message), action("note"))
        for proposal in (action("submit"), action("test"), action("note", "<|"),
                         action("read", "x"*3300), dict(action("note"), approved=True),
                         action("note", "\ud800"), action("shell"), action("note", 2)):
            self.assertIsNone(session.parse(json.dumps(proposal), message))
        self.assertIsNone(session.parse('{"op":"note","op":"draft"}', message))
        with self.assertRaises(Halt):
            runtime.allocation("admin")
        with self.assertRaises(Halt):
            instruments.validate(dict(QUESTION, mode="wide"))

    def test_stagnation_and_reserves(self):
        w = session.Workspace()
        left = dict(calls=8, tools=6, tokens=6000, output=3000)
        self.assertEqual(session.schedule(w, left, True, False), "act")
        for goal in ("a", "b"):
            w.record("search", action("search", "one", goal), {})
        self.assertEqual(w.repeated, 1)
        self.assertEqual(session.schedule(w, left, True, False), "synthesize")
        self.assertEqual(session.schedule(w, left, False, False), "act")
        w.save("bad draft", dict(verdict="Fail"))
        self.assertEqual(session.schedule(w, left, True, False), "repair")
        w.save("bad draft", dict(verdict="Fail"))
        self.assertEqual(session.schedule(w, left, True, False), "reframe")
        self.assertNotIn("bad draft", w.context(reset=True))
        self.assertEqual(session.schedule(w, dict(left, calls=0), True, False), "exhausted")
        w.save(ANSWER, instruments.incident(QUESTION, ANSWER))
        self.assertEqual(session.schedule(w, dict(left, calls=0), True, False), "finish")
        self.assertEqual(session.schedule(w, left, True, False), "challenge")
        self.assertEqual(session.schedule(w, left, True, True), "resolve")
        self.assertEqual(session.schedule(w, dict(left, tools=1), False, False), "close")
        self.assertEqual(list(w.shelf), ["v1", "v2", "v3"])


class GuardedReplay(TestCase):
    def setUp(self):
        room = TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.path = Path(room.name)
        self.plant = Plant(self.path)
        (self.path/"input.json").write_bytes(encode(QUESTION))
        self.pins = runtime.Sources(self.path)
        self.db = Ledger(self.plant, "job")
        self.model = Local("q40")
        self.guard = Guard(self.db, self.pins)
        self.cell = runtime.Studio(self.guard, self.model, "supervised")

    def test_privileges_and_stop(self):
        for role in ("L3", "QA", "GOV"):
            with self.assertRaisesRegex(Halt, "qualified"):
                self.cell.tool(role, lab.LAB)
        self.plant.request_stop()
        with self.assertRaisesRegex(Halt, "GOV stop"):
            self.cell.tool("L1", lab.LAB)
        self.assertEqual(self.cell.totals["tools"], 0)

    def test_preflight_denial_replays(self):
        with patch.object(self.model, "count", return_value=4090):
            stats = runtime.execute(self.cell, QUESTION)
        self.assertEqual((stats["status"], stats["reason"]), ("Blocked", "token budget"))
        self.db.seal()
        self.assertEqual(runtime.replay_at(self.db.path, self.pins, QUESTION, "supervised"), stats)

    def test_regressing_revision_rechecks_the_original(self):
        rows = iter([json.dumps(action("draft")), ANSWER, json.dumps(action("compare", "1=1")), "wrong"])
        def generate(message, limit, seed, timeout):
            return dict(text=next(rows), input=100, output=20, seed=seed, limit=False,
                        prompt=version(self.model.prompt(message)))
        with patch.object(self.model, "count", return_value=100), patch.object(self.model, "generate", generate):
            self.cell = runtime.Studio(self.guard, self.model, "supervised")
            stats = runtime.execute(self.cell, QUESTION)
        self.db.seal()
        g3 = decode(read(self.db.path/"g3.json"))["material"]
        self.assertEqual(g3["terminal"], "restore after regression")
        self.assertEqual(g3["first"], g3["current"])
        self.assertEqual([v["check"]["verdict"] for v in g3["workspace"]["versions"]],
                         ["Pass", "Fail", "Pass"])
        self.assertEqual(stats["tools"], 5)
        self.assertEqual(stats["status"], "Review")
        self.assertEqual(runtime.replay_at(self.db.path, self.pins, QUESTION, "supervised"), stats)
        self.assertFalse((self.db.path/"permit.json").exists())
