"""Boundary tests for E10. Fixtures never count as repairs or production."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cpe.generative import plugins, runtime, verify
from cpe.generative.__main__ import installation
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, audit, decode, encode, read
from test_graph_e6 import Inject

ROOT = Path(__file__).resolve().parents[1]
ORDER = ROOT/"examples/e9/final/harbor.json"
QA = ROOT/"examples/e10/qa/harbor.json"
SHORT = ROOT/"examples/e6/pilot.json"


class Generation(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.plant = Plant(self.base/"plant")
        self.request = decode(read(ORDER))["request"]

    def test_operator_scope(self):
        for name in ("formula", "literal"):
            equipment, selection = installation("q40/"+name, ORDER)
            self.assertEqual(equipment.profile, Local("q40").profile)
            self.assertEqual(selection.harness, name)
            with self.assertRaises(Halt):
                plugins.manifest(plugins.Selection(harness=name, optimizer="guide"))
            row = runtime.submit(self.plant, name, self.request, ORDER, Inject([]),
                                 route="partition", selection=selection)
            self.assertEqual((row["status"], row["calls"]), ("Blocked", 0))

    def test_assurance_mismatch_before_sampling(self):
        order = decode(read(SHORT))
        for name, src, expected in (("wrong", SHORT, None), ("stale", ORDER, "obsolete")):
            query = self.request if src == ORDER else order["request"]
            stats = runtime.submit(self.plant, name, query, src, Inject([]), assurance=QA,
                                   expected_assurance=expected)
            self.assertEqual((stats["status"], stats["calls"]), ("Blocked", 0))
            self.assertNotIn("delivery.zip", audit(self.plant.lookup(name)))

    def test_extra_gate_and_no_hidden_work_context(self):
        source = Inject(["    return dict(days=0, spells=0, longest=0)"]*2)
        row = runtime.submit(self.plant, "example", self.request, ORDER, source, assurance=QA)
        self.assertEqual(row["status"], "Exhausted")
        path = self.plant.lookup("example")
        g1 = decode(read(path/"g1.json"))
        g2 = decode(read(path/"g2.json"))
        self.assertEqual(g1["ac"][-1], g2["steps"]["qa"]["inspection"])
        self.assertEqual(g1["ac"][-1]["count"], 8)
        self.assertEqual(len(g1["functions"][0]["tests"]), 4)
        self.assertEqual(g1["ac"][-1]["approval"], g1["inputs"]["assurance"])
        events = list(map(decode, read(path/"events.jsonl").splitlines()))
        self.assertFalse(any("separator" in e["details"]["message"]["text"]
                             for e in events if e["event"] == "Inference"))

    def test_formula_assembly_and_inspector_veto(self):
        src = self.base/"order.json"
        order = decode(read(ORDER))
        api = order["interface"]
        api["args"] = ["values"]
        api["tests"] = [dict(args=[[1, 2]], expected=dict(days=2, spells=3, longest=2))]
        src.write_bytes(encode(order))
        proposal = dict(intermediate="list(values)", out_days="len(values_)",
                        out_spells="sum(values_)", out_longest="max(values_)")
        choice = plugins.Selection(harness="formula")
        for name, reply, ok in (("allowed", proposal, True),
                                ("extra", dict(proposal, arbitrary="1"), False),
                                ("statement", dict(proposal, out_days="2; pass"), False),
                                ("forbidden", dict(proposal, out_longest="eval(2)"), False)):
            model = Inject([reply, reply])
            model.profile = Local("q40").profile
            row = runtime.submit(self.plant, name, order["request"], src, model, selection=choice)
            path = self.plant.lookup(name)
            self.assertEqual(row["status"] == "Delivered", ok)
            self.assertEqual("permit.json" in audit(path), ok)
            if ok:
                verify.verify(path, src, order["request"])
                self.assertIn(b"values_ = (list(values))", read(path/"first.py"))
            if name == "forbidden":
                self.assertGreater(row["tools"], 0)

    def test_expressions_do_not_cross_field_boundaries(self):
        from cpe.generative.formula import contained
        self.assertTrue(contained("max([v for v in values if v > 1], default=0)"))
        for text in ("(]", "2), 1: (3", "2)#(", "2\n", "2\r", "'('", "(1", "2\\", "2;3"):
            self.assertFalse(contained(text), text)

    def test_inspector_cannot_be_downgraded_on_replay(self):
        from audit_e6 import Transcript
        from zipfile import ZipFile
        with ZipFile(ROOT/"records/e9/traces.zip") as z:
            events = map(decode, z.read("candidate/runs/harbor/events.jsonl").splitlines())
            calls = [e["details"] for e in events if e["event"] == "Inference"]
        source = Transcript(Local("q40").profile, calls)
        stats = runtime.submit(self.plant, "checked", self.request, ORDER, source, assurance=QA)
        self.assertEqual(stats["status"], "Delivered")
        path = self.plant.lookup("checked")
        self.assertEqual(decode(read(path/"evidence.json"))["result"]["checked"], 8)
        verify.verify(path, ORDER, self.request, assurance=QA)
        with self.assertRaises(Halt):
            verify.verify(path, ORDER, self.request)
        changed = self.base/"changed.json"
        changed.write_bytes(read(QA)+b" ")
        with self.assertRaises(Halt):
            verify.verify(path, ORDER, self.request, assurance=changed)
