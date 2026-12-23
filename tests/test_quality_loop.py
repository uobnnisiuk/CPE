"""Injected observations and candidate replies, separate from all repair measurements."""
import json
from unittest import TestCase
from unittest.mock import patch

from cpe.generative import quality, software, runtime, equipment, verify
from cpe.plant import Halt, decode, digest, encode, read
import test_generation as fixture


class Observation(TestCase):
    def setUp(self):
        self.fs = [dict(name="same", args=["x"], uses=[], spec="identity", tests=[
            dict(args=[i], expected=i) for i in range(3)])]

    def observe(self, expr):
        code = "def same(x): return "+expr
        local = equipment.diagnose(code, self.fs)
        old = equipment.inspect(code, self.fs)
        self.assertEqual((local["verdict"], local["errors"]), (old["verdict"], old["errors"]))
        return software.observe(local, self.fs, code)

    def test_progress_beyond_first_failure(self):
        a = self.observe("x+1")
        b = self.observe("1")
        d = quality.decide(b, a, 2, 3, {})
        self.assertEqual(d["delta"]["resolved"], ["same/1"])
        self.assertEqual(d["delta"]["remaining"], ["same/0", "same/2"])
        self.assertTrue(d["delta"]["progress"])
        self.assertEqual(d["action"], "boundary")

    def test_regression_and_unobserved(self):
        a = self.observe("1")
        b = self.observe("0")
        d = quality.decide(b, a, 2, 3, {})
        self.assertEqual(d["delta"]["introduced"], ["same/1"])
        self.assertEqual(d["action"], "stalled")
        c = self.observe("open(x)")
        delta = quality.change(b, c)
        self.assertFalse(delta["progress"])
        self.assertEqual(delta["resolved"], [])
        self.assertEqual(len(delta["unobserved"]), 3)
        self.assertEqual(c["failures"][0]["kind"], "capability")

    def test_no_progress_by_changed_output(self):
        self.assertFalse(quality.change(self.observe("x+1"), self.observe("x-1"))["progress"])

    def test_parent_escalation(self):
        spec = dict(self.fs[0], name="child", uses=["same"])
        result = dict(checked=1, verdict="Fail", errors=["same modified input arguments"])
        obs = software.observe(result, self.fs+[spec], "child")
        self.assertEqual(quality.decide(obs, None, 1, 3, {"same":"locked"})["action"], "refer-parent")

    def test_mutation_is_not_overlooked(self):
        f = dict(self.fs[0], tests=[dict(args=[[0]], expected=[]) for _ in range(4)])
        r = equipment.diagnose("def same(x): x.clear(); return x", [f])
        self.assertEqual((r["verdict"], r["checked"]), ("Fail", 1))
        self.assertEqual(software.observe(r, [f], "draft")["failures"][0]["strategy"], "preserve")


class Adaptive(TestCase):
    setUp = fixture.Production.setUp

    def submit(self, name, *replies):
        model = fixture.Fixture(json.dumps(fixture.PLAN), *replies)
        stats = runtime.submit(self.plant, name, self.query, self.path, model, loop="e5")
        p = self.plant.lookup(name)
        return p, stats, list(map(decode, read(p/"events.jsonl").splitlines()))

    def test_success_and_repair_trace(self):
        p, stats, events = self.submit("repair", fixture.SOURCE[0], fixture.BAD, fixture.SOURCE[1])
        self.assertEqual((stats["status"], stats["reused"]), ("Delivered", 1))
        prompt = [r["details"]["message"]["text"] for r in events if r["event"] == "Inference"][-1]
        self.assertNotIn("Planning suggestion", prompt)
        self.assertIn("actual=9", prompt)
        self.assertIn("def square", prompt)
        self.assertEqual([e["details"]["strategy"] for e in events if e["event"] == "Repair"], ["revise"])
        next(e for e in events if e["event"] == "Assessment")["details"]["decision"]["action"] = "forged"
        content = b"".join(json.dumps(e).encode()+b"\n" for e in events)
        (p/"events.jsonl").write_bytes(content)
        manifest = decode(read(p/"manifest.json"))
        manifest["events.jsonl"] = digest(content)
        (p/"manifest.json").write_bytes(encode(manifest))
        with self.assertRaises(Halt):
            verify.check(p, runtime.Inputs(self.path), self.query, fixture.Fixture.profile)

    def test_forbidden_operation_is_not_carried_forward(self):
        p, stats, events = self.submit("repair", "def square(n): return open(n)", *fixture.SOURCE)
        self.assertEqual(stats["status"], "Delivered")
        prompt = [r["details"]["message"]["text"] for r in events if r["event"] == "Inference"][2]
        self.assertNotIn("open(n)", prompt)
        self.assertIn("Rejected check: capability", prompt)

    def test_parent_is_not_editable(self):
        real = equipment.diagnose
        def injected(src, fs):
            if len(fs) == 2:
                return dict(verdict="Fail", checked=1, errors=["square modified input arguments"])
            return real(src, fs)
        with patch.object(equipment, "diagnose", injected):
            p, stats, events = self.submit("parent", *fixture.SOURCE)
        self.assertEqual((stats["status"], stats["repairs"]), ("Blocked", 0))
        self.assertEqual([e["details"]["inspect_parents"] for e in events
                          if e["event"] == "Escalate"], [["square"]])
        self.assertFalse((p/"permit.json").exists())

    def test_qa_is_terminal(self):
        real = equipment.inspect
        def missing(src, fs, **opts):
            if opts.get("observe"):
                return real(src, fs, **opts)
            return dict(verdict="Inconclusive", checked=0, errors=["unavailable"])
        with patch.object(equipment, "inspect", missing):
            p, stats, events = self.submit("qa", *fixture.SOURCE)
        self.assertEqual((stats["status"], stats["repairs"]), ("Blocked", 0))
        self.assertTrue((p/"evidence.json").exists())
        self.assertFalse((p/"permit.json").exists())
        self.assertFalse((p/"delivery.zip").exists())
