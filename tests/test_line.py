import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cpe import equipment, line, plant, quality
from cpe.meta import experiment, limit
from cpe.plant import Halt, Ledger, Plant, audit, decode, encode, read


class System(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.p = Plant(root / "factory")
        self.order = root / "pilot.json"
        self.gold = root / "key.json"
        self.order.write_bytes(read(Path("examples/pilot.json")))
        self.gold.write_bytes(read(Path("examples/pilot.gold.json")))

    def make(self, name="one", status="Delivered", **kw):
        stats = line.run(self.p, name, self.order, self.gold, **kw)
        path = self.p.lookup(name)
        self.assertEqual(status, stats["status"], stats)
        manifest = audit(path)
        self.assertEqual("delivery.json" in manifest, status == "Delivered")
        return stats

    def test_lifecycle(self):
        s = self.make()
        self.assertGreater(s["inferences"], 6)
        self.assertEqual(s["rework"], 1)
        events = [decode(x) for x in read(self.p.lookup("one") / "events.jsonl").splitlines()]
        phases = ["Generated", "StageAccepted", "Produced", "Inspected", "evidence",
                  "ProductAccepted", "Permitted", "Delivered", "performance", "Continue"]
        self.assertEqual([x["event"] for x in events if x["event"] in phases], phases)
        self.assertEqual({x["channel"] for x in events},
                         {"control", "data", "governance", "resource", "observation"})

    def test_stop_and_resume(self):
        self.p.stop()
        self.assertEqual(self.make(status="Blocked")["calls"], 0)
        self.p.resume()
        self.make("new")
        with self.assertRaises(FileExistsError):
            self.make("new")

    def test_stop_between_permission_and_delivery(self):
        original = Ledger.send

        def trip(db, *args, **kw):
            original(db, *args, **kw)
            if args[3] == "Permitted":
                self.p.stop_file.touch()

        with patch.object(Ledger, "send", trip):
            self.assertEqual(self.make(status="Blocked")["reason"], "GOV stop")

    def test_stale_order_and_oracle(self):
        original = quality.release
        for index, path in enumerate((self.order, self.gold)):
            def revise(*args):
                path.write_bytes(read(path) + b" ")
                original(*args)
            with patch.object(line, "release", revise):
                self.assertIn("stale", self.make("change" + str(index), "Blocked")["reason"])

    def test_missing_proof(self):
        original = plant.save_new

        def fail(path, data):
            if path.name == "evidence.json":
                raise OSError("disk full")
            original(path, data)

        with patch.object(plant, "save_new", fail):
            self.make(status="Blocked")
        self.assertFalse((self.p.lookup("one") / "gate.json").exists())

    def test_qa_rejects_confident_wrong_label(self):
        original = equipment.Classifier.predict

        def bad(model, role, text):
            result = original(model, role, text)
            if role == "L1" and text.startswith("出荷"):
                result["label"] = "control"
            return result

        with patch.object(equipment.Classifier, "predict", bad):
            self.assertEqual(self.make(status="Blocked")["reason"], "QA denied")
        proof = decode(read(self.p.lookup("one") / "evidence.json"))
        self.assertIn("assignment P03", proof["checks"][0]["errors"])

    def test_invalid_gold(self):
        self.gold.write_text("{}")
        self.make(status="Blocked")
        result = decode(read(self.p.lookup("one") / "evidence.json"))
        self.assertEqual(result["checks"][0]["verdict"], "Inconclusive")

    def test_changed_target(self):
        original = equipment.inspect

        def mutate(request):
            r = original(request)
            request["product"]["batch"] = "other"
            return r

        with patch.object(equipment, "inspect", mutate):
            self.assertIn("changed", self.make(status="Blocked")["reason"])

    def test_tamper_after_qa(self):
        original = quality.release
        for kind in ("g3", "evidence", "gate"):
            def tamper(db, *args):
                (db.path / (kind + ".json")).write_text("{}")
                original(db, *args)
            with patch.object(line, "release", tamper):
                self.assertIn("changed", self.make(kind, "Blocked")["reason"])

    def test_equipment_unavailable_and_recovery(self):
        original = equipment.Classifier.predict
        for once in (True, False):
            errors = []

            def flaky(model, role, text):
                if role == "L1" and (not once or not errors):
                    errors.append(text)
                    raise TimeoutError
                return original(model, role, text)

            with patch.object(equipment.Classifier, "predict", flaky):
                result = self.make("short" if once else "long", "Delivered" if once else "Blocked")
                self.assertEqual(result["recoveries"], 1)

    def test_partial_rebuild(self):
        self.make()
        data = decode(read(self.order))
        data["tickets"][0]["minutes"] += 1
        self.order.write_bytes(encode(data))
        self.assertEqual(self.make("two", previous="one")["reused"], 5)
        affected = decode(read(self.p.lookup("two") / "validity.json"))
        self.assertEqual(affected["invalidate"], ["P01", "pack", "inspect"])

    def test_trial_without_auto_approval(self):
        self.make()
        result = experiment(self.p, "test", "one", self.order, self.gold)
        self.assertEqual(result["action"], "Reject")
        shadow = self.p.lookup(result["trial"])
        self.assertEqual(decode(read(shadow / "summary.json"))["status"], "Exhausted")
        self.assertFalse((shadow / "delivery.json").exists())
        self.make("hold", "Blocked", previous=result["trial"])
        with self.assertRaises(Halt):
            limit(dict(attempts=1, rationale="", observed=1, skip_qa=True))

    def test_governance(self):
        with self.assertRaises(Halt):
            Ledger(self.p, "../out")
        db = Ledger(self.p, "scope")
        with self.assertRaises(Halt):
            db.put("L1", "gate", {})
        with self.assertRaises(Halt):
            db.put("IMP", "approval", {})
        with self.assertRaises(Halt):
            line.Recipe(3).config()
        with self.assertRaises(Halt):
            equipment.XRI.request(None, "L1", "inspect", {})
        with self.p.lock("worker"):
            with self.assertRaises(Halt):
                self.make()

    def test_duplicate_id(self):
        obj = decode(read(self.order))
        obj["tickets"].append(obj["tickets"][0])
        self.order.write_bytes(encode(obj))
        self.make(status="Blocked")

    def test_change_in_training_moves_predictions(self):
        corpus = decode(read(plant.HERE / "training.json"))
        model = equipment.Classifier(corpus)
        doc = "検査器の誤判定"
        self.assertEqual(model.predict("L1", doc)["label"], "quality")
        labels = corpus["L1"]
        labels["control"], labels["quality"] = labels["quality"], labels["control"]
        self.assertEqual(equipment.Classifier(corpus).predict("L1", doc)["label"], "control")
