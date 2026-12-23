"""Read scopes, last-reader barriers, recovery and negative trace verification."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from cpe.plant import Halt, Plant, audit, decode, digest, encode, read
from cpe.orders import engine, planning, runtime
from cpe.orders.intake import resolve
from cpe.orders.profiles import maintenance, comparison
from test_orders import ASSETS, MAINT, zipped


class Lifetime(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name)/"order.zip"
        self.plant = Plant(Path(temp.name)/"orders")

    def order(self, name, request=MAINT, files=ASSETS, choose=min):
        self.src.write_bytes(zipped(files))
        result = runtime.submit(self.plant, name, request, self.src, controls=engine.Controls(choose_ready=choose))
        path = self.plant.lookup(name)
        self.assertEqual(result["status"], "Delivered", result)
        self.assertEqual(runtime.verify(path, self.src, request)["status"], "Verified")
        return path, [decode(x) for x in read(path/"events.jsonl").splitlines()]

    def test_observer_holds_ancestor_across_repair(self):
        seen = []
        original = maintenance.local
        def observe(node, value, context):
            seen.append((node, sorted(context)))
            original(node, value, context)
            if node in ("ranked", "durations"):
                context["master"].clear()  # must not change the accepted table
        with patch.object(maintenance, "local", observe), patch.dict(
                engine.TOOLS, priority=("L1", lambda *_: [])):
            path, events = self.order("retry")
        self.assertEqual([keys for n, keys in seen if n == "ranked"], [["master"], ["master"]])
        self.assertEqual([keys for n, keys in seen if n == "summary.json"], [[]])
        last = [e for e in events if e["event"] == "last-use" and "master" in e["details"]["released"]]
        self.assertEqual([x["details"]["node"] for x in last], ["ranked"])
        self.assertLess(next(x["seq"] for x in events if x["event"] == "Repair"), last[0]["seq"])
        self.assertEqual(decode(read(path/"summary.json"))["rework"], 1)

    def test_context_contract_cannot_reach_siblings_or_result(self):
        c = resolve(MAINT, ASSETS)
        for node, parents in (("events", ["master"]), ("ranked", ["ranked"]),
                              ("ranked", ["master", "master"]), ("master", ["qa"])):
            with patch.dict(maintenance.OBSERVE, {node: parents}), self.assertRaises(Halt):
                planning.validate(c, planning.graph(c), dict(calls=256, attempts=2, workers=1),
                                  2, lambda *_: True)

    def test_changed_observation_or_retention_evidence(self):
        path, events = self.order("tamper")
        for name, field in (("last-use", "released"), ("work", "observed")):
            altered = [dict(row, details=dict(row["details"])) for row in events]
            event = next(e for e in altered if e["event"] == name and e["details"][field])
            event["details"][field] = {}
            data = "".join(json.dumps(e)+"\n" for e in altered).encode()
            (path/"events.jsonl").write_bytes(data)
            manifest = decode(read(path/"manifest.json"))
            manifest["events.jsonl"] = digest(data)
            (path/"manifest.json").write_bytes(encode(manifest))
            audit(path)
            with self.assertRaises(Halt):
                runtime.verify(path, self.src, MAINT)

    def test_shared_data_lives_to_last_reader_in_both_orders(self):
        files = {"plan.csv": "区,数\nA,9\nB,2\n", "actual.csv": "数,区\n7,A\n1,B\n"}
        request = "区別に数の計画実績を照合し、差異表、要確認一覧、概況報告を作成してください"
        seen, outputs = {}, set()
        original = comparison.local
        def inspect(node, value, scope):
            self.assertEqual(set(scope), set(comparison.OBSERVE.get(node, ())))
            original(node, value, scope)
        with patch.object(comparison, "local", inspect):
            for name, choose in (("asc", min), ("desc", max)):
                path, events = self.order(name, request, files, choose)
                outputs.add(read(path/"delivery.zip"))
                stages = [e["details"]["node"] for e in events if e["event"] == "StageAccepted"]
                seen[name] = stages
                retired = {key: e["details"]["node"] for e in events if e["event"] == "last-use"
                           for key in e["details"]["released"]}
                for key, readers in (("joined", ["exceptions", "comparison.csv", "brief.txt"]),
                                     ("exceptions", ["review.csv", "brief.txt"])):
                    self.assertEqual(retired[key], max(readers, key=stages.index))
                self.assertFalse({"review.csv", "brief.txt", "comparison.csv"} & retired.keys())
        self.assertNotEqual(seen["asc"], seen["desc"])
        self.assertEqual(len(outputs), 1)
