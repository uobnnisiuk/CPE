"""Controlled ledger mutations. No model calls or production measurements."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cpe.generative import runtime, verify
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, audit, decode, digest, encode, read
from test_graph_e6 import Inject


ORDER = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"


class Evidence(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        plant = Plant(Path(area.name)/"test")
        self.request = decode(read(ORDER))["request"]
        model = Inject(["    return dict(size=len(values), total=sum(values), negative=sum(x<0 for x in values))"])
        model.profile = Local().profile
        stats = runtime.submit(plant, "test", self.request, ORDER, model)
        self.assertEqual(stats["status"], "Delivered")
        self.path = plant.lookup("test")
        self.log = self.path/"events.jsonl"
        self.original = read(self.log)
        self.assertEqual(verify.verify(self.path, ORDER, self.request)["status"], "Verified")

    def rows(self):
        return [decode(line) for line in self.original.splitlines()]

    def deny(self, rows):
        # Keep the manifest and event numbers consistent to test semantic checks.
        for i, row in enumerate(rows, 1):
            row["seq"] = i
        self.log.write_text("".join(json.dumps(row)+"\n" for row in rows))
        path = self.path/"manifest.json"
        manifest = decode(read(path))
        manifest["events.jsonl"] = digest(read(self.log))
        path.write_bytes(encode(manifest))
        audit(self.path)
        with self.assertRaises(Halt):
            verify.verify(self.path, ORDER, self.request)

    def test_authority_and_targets(self):
        for event, field in (("Produced", "target"), ("inspect", "target"),
                             ("Inspected", "sender"), ("ProductAccepted", "channel"),
                             ("Permitted", "to"), ("Delivered", "sender")):
            with self.subTest(event=event):
                rows = self.rows()
                item = next(r for r in rows if r["event"] == event)
                if field == "target":
                    item["details"][field] = "wrong package"
                else:
                    item[field] = "L1"
                self.deny(rows)

    def test_local_pair_cannot_stand_in_for_qa(self):
        rows = self.rows()
        call = next(i for i, r in enumerate(rows) if r["event"] == "inspect-code")
        rows[call].update(event="test", sender="L1")
        rows[call+1].update(to="L1")
        self.deny(rows)

    def test_qa_order_and_cardinality(self):
        for fault in ("missing", "duplicate", "late"):
            with self.subTest(fault=fault):
                rows = self.rows()
                i = next(i for i, r in enumerate(rows) if r["event"] == "inspect")
                command = rows.pop(i)
                if fault == "duplicate":
                    rows[i:i] = [command, dict(command)]
                if fault == "late":
                    rows.insert(i+2, command)
                self.deny(rows)

    def test_elapsed_totals(self):
        for event in ("Inference", "Tested"):
            for value in (None, -1, False, 10**12):
                with self.subTest(event=event, value=value):
                    rows = self.rows()
                    details = next(r["details"] for r in reversed(rows) if r["event"] == event)
                    if value is None:
                        details.pop("elapsed_ns")
                    else:
                        details["elapsed_ns"] = value
                    self.deny(rows)
