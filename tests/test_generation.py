"""Injected transport and control failures. Not part of the LLM experiment."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cpe.generative import equipment, planning, runtime, verify, workflow
from cpe.generative.llama import Local
from cpe.plant import Halt, Ledger, Plant, audit, decode, digest, read, version, encode

PLAN = dict(steps={"square": dict(needs="(input)", attempts=2, approach="multiply"),
                   "transform": dict(needs="square", attempts=2, approach="apply")}, gate="inspect")
SOURCE = ("def square(n): return n*n", "def transform(x): return square(x)+1")
BAD = "def transform(x): return square(x)"


class Fixture:
    profile = {"id": "test-injected", "context": 4096}

    def __init__(self, *script):
        self.script = iter(script)

    def count(self, msg, timeout):
        return 100

    def generate(self, msg, limit, seed, timeout):
        response = next(self.script)
        if isinstance(response, Exception):
            raise response
        if msg.get("start"):
            response = "    "+response.split(": ", 1)[1]
        return dict(text=response, input=100, output=20, seed=seed,
                    prompt=version(Local().prompt(msg)), limit=False)


class Production(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.plant = Plant(root/"plant")
        self.path = root/"case.json"
        self.query = "Implement both interfaces."
        self.order = dict(request=self.query, functions=[
            dict(name="square", spec="Square", args=["n"], uses=[],
                 tests=[dict(args=[3], expected=9)]),
            dict(name="transform", spec="Add one to the square", args=["x"], uses=["square"],
                 tests=[dict(args=[3], expected=10)])])
        self.path.write_bytes(encode(self.order))

    def run_case(self, name, status, *script, arm="B"):
        stats = runtime.submit(self.plant, name, self.query, self.path, Fixture(*script), arm=arm, loop="e4")
        self.assertEqual(stats["status"], status, stats)
        path = self.plant.lookup(name)
        self.assertEqual("delivery.zip" in audit(path), status == "Delivered")
        return path, stats

    def test_agent_repair_and_reuse(self):
        path, s = self.run_case("repair", "Delivered", json.dumps(PLAN), SOURCE[0], BAD, SOURCE[1])
        self.assertEqual((s["repairs"], s["reused"], s["calls"]), (1, 1, 4))
        events = [decode(row) for row in read(path/"events.jsonl").splitlines()]
        messages = [e["details"]["message"]["text"] for e in events if e["event"] == "Inference"]
        self.assertIn("actual=9", messages[-1])
        self.assertIn("return square(x)", messages[-1])
        self.assertIn("return square(x)", read(path/"first.py").decode())
        self.assertFalse(s["first"])

    def test_flat_has_real_repair_opportunity(self):
        _, s = self.run_case("flat", "Delivered", SOURCE[0].replace(": ", ":\n    ")+"\n"+BAD, "\n".join(SOURCE), arm="A")
        self.assertEqual((s["plan_calls"], s["repairs"]), (0, 1))

    def test_transport_recovery(self):
        _, s = self.run_case("transport", "Delivered", TimeoutError(), json.dumps(PLAN), *SOURCE)
        self.assertEqual((s["recoveries"], s["repairs"]), (1, 0))
        self.assertEqual(s["output_tokens"], 220+60)
        self.run_case("absent", "Blocked", TimeoutError(), TimeoutError())

    def test_invalid_proposal(self):
        for i, value in enumerate(({**PLAN, "gate":"skip"}, {**PLAN, "steps":{}},
                                   {**PLAN, "tool":"shell"},
                                   {**PLAN, "steps": {**PLAN["steps"], "square":
                                    dict(needs="transform", attempts=2, approach="x")}},
                                   {**PLAN, "steps": {**PLAN["steps"], "square":
                                    dict(needs="(input)", attempts=100, approach="x")}})):
            bad = json.dumps(value)
            p, _ = self.run_case("deny"+str(i), "Exhausted", bad, bad)
            self.assertFalse((p/"g2.json").exists())
        p, stats = self.run_case("corrected", "Delivered", "invalid", json.dumps(PLAN), *SOURCE)
        self.assertEqual(stats["rejected"], 1)

    def test_same_defect_ends_without_shipping(self):
        p, stats = self.run_case("stall", "Exhausted", json.dumps(PLAN), SOURCE[0], BAD, BAD)
        self.assertIn("same unresolved defect", stats["reason"])
        self.assertFalse((p/"gate.json").exists())

    def test_qa_denial(self):
        real = equipment.inspect
        def injected(src, cases):
            injected.calls += 1
            if injected.calls == 3:
                return dict(verdict="Inconclusive", errors=["outage"], checked=0)
            return real(src, cases)
        injected.calls = 0
        with patch.object(equipment, "inspect", injected):
            p, _ = self.run_case("missing", "Blocked", json.dumps(PLAN), *SOURCE)
        self.assertTrue((p/"evidence.json").exists())
        self.assertFalse((p/"permit.json").exists())

    def test_approval_does_not_bypass_interlock(self):
        send = Ledger.send
        for fault in ("stop", "source", "evidence"):
            original = self.path.read_bytes()
            def inject(db, ch, sender, to, event, **details):
                send(db, ch, sender, to, event, **details)
                if event == "Permitted":
                    if fault == "stop":
                        self.plant.stop_file.touch()
                    elif fault == "source":
                        self.path.write_bytes(b"changed")
                    else:
                        (db.path/"evidence.json").write_bytes(b"{}")
            with patch.object(Ledger, "send", inject):
                self.run_case(fault, "Blocked", json.dumps(PLAN), *SOURCE)
            self.path.write_bytes(original)
            if fault == "stop":
                self.plant.resume()

    def test_input_and_budget(self):
        with self.assertRaises(Halt):
            planning.compile_order(self.order, "Other")
        self.order["functions"][0]["uses"] = ["transform"]
        with self.assertRaises(ValueError):
            planning.compile_order(self.order, self.query)
        with patch.object(Fixture, "count", return_value=4095):
            _, s = self.run_case("limit", "Exhausted")
        self.assertEqual(s["output_tokens"], 0)

    def test_ledger_replay(self):
        p, _ = self.run_case("run", "Delivered", json.dumps(PLAN), *SOURCE)
        raw = read(p/"events.jsonl")
        def check():
            audit(p)
            return verify.check(p, runtime.Inputs(self.path), self.query, Fixture.profile)
        self.assertIn("return square(x)+1", check())
        for event, field in (("Delivered", "package"), ("Inference", "seed"),
                             ("StageAccepted", "target"), ("authorized", "action"),
                             ("Tested", "target"), ("Inference", "message")):
            rows = [decode(row) for row in raw.splitlines()]
            next(e for e in rows if e["event"] == event)["details"][field] = "invalid"
            data = b"".join(json.dumps(e).encode()+b"\n" for e in rows)
            (p/"events.jsonl").write_bytes(data)
            manifest = decode(read(p/"manifest.json"))
            manifest["events.jsonl"] = digest(data)
            (p/"manifest.json").write_bytes(encode(manifest))
            with self.assertRaises(Halt):
                check()

    def test_stop_during_tokenization(self):
        def stop(*args):
            self.plant.stop_file.touch()
            return 10
        with patch.object(Fixture, "count", stop), patch.object(Fixture, "generate") as sample:
            self.run_case("tokenizing", "Blocked")
            sample.assert_not_called()

    def test_echo_boundary(self):
        prefix = SOURCE[0]+"\n"
        suffix = workflow.join([SOURCE[1], prefix])
        self.assertEqual(workflow.extract(suffix, prefix, "prefix-v1"), suffix)
        self.assertEqual(workflow.extract(suffix, prefix), SOURCE[1]+"\n")
        changed = suffix.replace("n*n", "n+n")
        self.assertEqual(workflow.extract(changed, prefix), changed)
        self.assertEqual(workflow.extract(workflow.join([prefix, SOURCE[1]]), prefix), SOURCE[1]+"\n")

    def test_same_candidate_different_harness(self):
        echo = workflow.join([SOURCE[1], SOURCE[0].replace(": ", ":\n    ")])
        _, s = self.run_case("normalized", "Delivered", json.dumps(PLAN), SOURCE[0], echo)
        self.assertEqual(s["calls"], 3)
        bad = echo.replace("n*n", "n+n")
        self.run_case("replacement", "Exhausted", json.dumps(PLAN), SOURCE[0], bad, bad)
