"""Injected control tests, separate from the independently graded cohorts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cpe.generative import dataflow, plugins, runtime, verify
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, audit, decode, encode, read
from test_graph_e6 import Inject

ORDER = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"
TERMS = dict(size="count(values)", negative="count(lt(values,0))", total="sum(values)")


class Synthesis(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.plant = Plant(self.root)
        self.order = decode(read(ORDER))
        self.src = ORDER
        self.path = self.plant.runs/"sample"

    def make(self, proposals, status, mode="synthesis", **kwargs):
        model = Inject(proposals)
        model.profile = Local("q40").profile
        row = runtime.submit(self.plant, "sample", self.order["request"], self.src, model,
                             selection=plugins.Selection(harness=mode), **kwargs)
        self.assertEqual(row["status"], status, row)
        files = audit(self.path)
        for file in ("delivery.zip", "permit.json", "gate.json"):
            self.assertEqual(file in files, status == "Delivered")
        if status == "Delivered":
            verify.verify(self.path, self.src, self.order["request"])
        return row

    def test_untrusted_expressions(self):
        for term in ("True", "0", "plus(1,2)", "sum(x)", "lt(values,0)", "count(-1)",
                     "len(values)", "sum(values)\npass", "__import__('os')", "sum(values[0])",
                     "sum(" + "neg("*10 + "values" + ")"*11, "count(gt(values,9999))"):
            with self.subTest(term=term), self.assertRaises(Halt):
                dataflow.compile_terms(self.order["interface"], dict(TERMS, total=term))
        shared = dataflow.compile_terms(self.order["interface"], dict(TERMS, total="sum(lt(values,0))"))
        self.assertEqual(len(shared["nodes"]), 4)
        self.assertEqual(len(set(shared["schedule"])), 4)

    def test_rejection_retry_and_lineage(self):
        row = self.make([dict(TERMS, gate="pass"), TERMS], "Delivered")
        self.assertEqual((row["calls"], row["rejected"], row["tools"]), (2, 1, 2))
        events = self.path/"events.jsonl"
        lines = [decode(x) for x in read(events).splitlines()]
        next(e for e in lines if e["event"] == "Lowered")["details"]["parents"] = {"false": "parent"}
        import json
        events.write_text("".join(json.dumps(x)+"\n" for x in lines))
        with self.assertRaises(Halt):
            verify.check(self.path, runtime.Inputs(ORDER), self.order["request"], Local("q40").profile)

    def test_wrong_semantics(self):
        self.make([dict(TERMS, total="min(values)")], "Exhausted")
        self.assertTrue((self.path/"first.py").exists())

    def test_stop(self):
        self.plant.stop()
        self.assertEqual(self.make([], "Blocked")["calls"], 0)

    def test_qa_preserved(self):
        self.order["interface"]["fields"]["size"] = "Number of nonzero integers"
        self.src = self.root/"repeat.json"
        self.src.write_bytes(encode(self.order))
        policy = dict(arg="values", ops=[dict(op="repeat", separator=0,
                      fields=dict(size="sum", total="sum", negative="sum"))])
        assurance = self.root/"inspection.json"
        from cpe.plant import digest
        assurance.write_bytes(encode(dict(contract="relations/1", attachment=digest(read(self.src)), policy=policy)))
        row = self.make([dict(TERMS, size="count(ne(values,0))", total="max(values)")], "Blocked", assurance=assurance)
        self.assertEqual(row["reason"], "QA denied")
