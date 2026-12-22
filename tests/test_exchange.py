"""Exchange, qualification, loop, trace and publication tests on synthetic inputs."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cpe import equipment
from cpe.orders import engine, planning, properties, runtime
from cpe.plant import HERE, Halt, Ledger, Plant, audit, decode, digest, encode, read
from cpe.resources import Bank, Device
from test_orders import ASSETS, MAINT, SIMPLE, zipped


def timeout(*args):
    raise TimeoutError


def malformed(*args):
    return ""


class Qualification(unittest.TestCase):
    def test_six_conditions_and_version(self):
        spec = engine.need("sum")
        device = Device("bench-v1", spec, frozenset({"L1"}), malformed)
        self.assertTrue(device.accepts(spec, "L1", 0, 1))
        for change in [dict(operation="parse"), dict(kind="inspector"), dict(io="sum/v0"),
                       dict(quality="approximate"), dict(domain="independent")]:
            self.assertFalse(device.accepts(replace(spec, **change), "L1", 0, 1))
        for d in [replace(device, online=False), replace(device, roles=frozenset({"QA"})),
                  replace(device, cost=2), replace(device, capacity=0)]:
            self.assertFalse(Bank([d]).eligible(spec, "L1", 1))
        self.assertFalse(device.accepts(spec, "L1", 0, 0))
        self.assertFalse(device.accepts(spec, "L1", 256, 1))
        with self.assertRaises(Halt):
            Bank([device, device])

    def test_classifier_equivalence_and_ineligible_role(self):
        corpus = decode(read(HERE / "training.json"))
        a, b = equipment.Classifier(corpus), equipment.IndexedClassifier(corpus)
        for role, samples in corpus.items():
            for texts in samples.values():
                for text in texts + ["未知", "start within budget", "small batch single worker"]:
                    self.assertEqual(a.predict(role, text), b.predict(role, text))
        pool = engine.install(corpus, {"multinomial-nb-v1"})
        self.assertFalse(pool.eligible(equipment.NEEDS["infer"], "L1", 10))
        for result in (None, {}, dict(label="fund", known=1, margin=float("nan")),
                       dict(label="fund", known=True, margin=3),
                       dict(label="parallel", known=3, margin=5)):
            with self.assertRaises(Halt):
                equipment.validate_proposal("L4", result)

    def test_cost_guard_before_graph(self):
        contract = {"kind": "group_sum", "products": ["totals.csv"]}
        with self.assertRaisesRegex(Halt, "resource ceiling"):
            planning.validate(contract, engine.graph(contract),
                              dict(attempts=2, workers=1, calls=7), 2, lambda *_: True)


class Exchange(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.plant = Plant(root / "plant")
        self.src = root / "x.csv"
        self.src.write_text("部署,件数\n総務,3\n開発,0\n総務,4\n")
        self.query = SIMPLE

    def submit(self, name, status="Blocked", **changes):
        stats = runtime.submit(self.plant, name, self.query, self.src,
                               controls=engine.Controls(**changes))
        path = self.plant.lookup(name)
        self.assertEqual(stats["status"], status, stats)
        manifest = audit(path)
        if status == "Delivered":
            self.assertEqual(runtime.verify(path, self.src, self.query)["package"],
                             manifest["delivery.zip"])
        else:
            self.assertTrue({"gate.json", "permit.json", "delivery.zip"}.isdisjoint(manifest))
        return path, stats

    def test_swapped_policy_and_model(self):
        self.src = self.src.with_suffix(".zip")
        self.src.write_bytes(zipped(ASSETS))
        self.query = MAINT
        first, _ = self.submit("first", "Delivered")
        second, _ = self.submit("second", "Delivered", choose_ready=max,
                                offline=frozenset({"priority-v1", "multinomial-nb-v1"}))
        self.assertEqual(read(first / "delivery.zip"), read(second / "delivery.zip"))
        def calls(p):
            return [e["details"]["device"] for e in map(decode, read(p / "events.jsonl").splitlines())
                    if e["sender"] == "XRI"]
        self.assertEqual(calls(second).count("indexed-nb-v1"), 2)
        self.assertIn("interval-priority-v1", calls(second))
        def start(p):
            return next(e["details"]["node"] for e in map(decode, read(p / "events.jsonl").splitlines())
                        if e["event"] == "work")
        self.assertNotEqual(start(first), start(second))

    def test_invalid_design_and_controller(self):
        def design(c):
            plan = engine.graph(c)
            plan["totals.csv"]["device"] = "verify"
            return plan
        self.submit("bad-design", design=design)
        self.submit("bad-ready", choose_ready=lambda _: "qa")
        self.submit("bad-operation", agent=lambda *_: "verify-v1")
        self.submit("missing", offline={"sum-v1", "ordered-sum-v1"})
        self.submit("absent", offline={"properties-v1"})
        self.submit("no-model", offline={"multinomial-nb-v1", "indexed-nb-v1"})
        self.submit("wrong-provider", offline={"absent-v1"})
        for i, field in enumerate(("qa", "table", "totals.csv")):
            self.submit("missing" + str(i), design=lambda c: {k: v for k, v in engine.graph(c).items()
                                                              if k != field})

    def test_recovery_and_repair(self):
        for name, fn, counts in [("outage", timeout, (1, 0)), ("defect", malformed, (0, 1))]:
            feedback = []
            def propose(work, choices, cause):
                feedback.append(cause)
                return choices[0]
            with patch.dict(engine.TOOLS, sum=("L1", fn)):
                path, s = self.submit(name, "Delivered", agent=propose)
            self.assertEqual((s["recoveries"], s["rework"]), counts)
            self.assertFalse(s["first_pass"])
            self.assertTrue(feedback[-1])
            self.assertEqual(decode(read(path / "g3.json"))["lineage"]["totals.csv"]["device"],
                             "ordered-sum-v1")

    def test_no_alternative_and_exhaustion(self):
        with patch.dict(engine.TOOLS, sum=("L1", timeout)):
            self.submit("none", offline={"ordered-sum-v1"})
            with patch.dict(engine.ALTERNATIVES, sum=replace(engine.ALTERNATIVES["sum"], run=malformed)):
                _, stats = self.submit("limit", "Exhausted")
                self.assertEqual(stats["attempts"], 3)

    def test_no_repair_for_bad_input_or_in_place_mutation(self):
        self.src.write_text("部署,件数\nA,-1\n")
        _, stats = self.submit("bad")
        self.assertEqual(stats["rework"] + stats["recoveries"], 0)
        self.src.write_text("部署,件数\nA,3\n")
        def destructive(rows, *args):
            rows.clear()
            return "部署,total\n"
        with patch.dict(engine.TOOLS, sum=("L1", destructive)):
            _, s = self.submit("mutate")
            self.assertIn("modified input", s["reason"])

    def test_qa_predicates_and_indeterminate(self):
        payload = dict(files={"s": self.src.read_text()}, contract=dict(kind="group_sum",
                       csv="s", group="部署", value="件数", products=["totals.csv"]))
        for val, verdict in [("総務,7\n開発,0", "Pass"), ('"総務",7\n開発,0', "Pass"),
                             ("総務,6\n開発,0", "Fail"), ("総務,7", "Fail")]:
            payload["products"] = {"totals.csv": "部署,total\n" + val + "\n"}
            self.assertEqual(properties.check(payload)["verdict"], verdict)
        for i, fn in enumerate((timeout, lambda _: {"verdict": "Pass"})):
            with patch.dict(engine.TOOLS, properties=("QA", fn)):
                path, _ = self.submit("qa" + str(i))
            self.assertEqual(decode(read(path / "evidence.json"))["result"]["verdict"], "Pass")

    def test_seal_failure_is_private(self):
        with patch.object(Ledger, "seal", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                runtime.submit(self.plant, "pending", self.query, self.src)
        with self.assertRaises(Halt):
            self.plant.lookup("pending")
        with self.assertRaises(FileExistsError):
            runtime.submit(self.plant, "pending", self.query, self.src)

    def test_resealed_inconsistency(self):
        p, _ = self.submit("record", "Delivered")
        log = p / "events.jsonl"
        original = read(log)
        for event, field, value in (("Inspected", "pass_all", False), ("authorized", None, None),
                                    ("StageAccepted", None, None), ("Delivered", "package", "0"),
                                    ("sum", "input", "0"), ("intake", "policy", "override"),
                                    ("Agent", "device", "other")):
            rows = list(map(decode, original.splitlines()))
            if field is None:
                rows = [e for e in rows if e["event"] != event]
            else:
                next(e for e in rows if e["event"] == event and e["channel"] != "resource"
                     )["details"][field] = value
            for n, e in enumerate(rows, 1):
                e["seq"] = n
            log.write_text("".join(json.dumps(e)+"\n" for e in rows))
            manifest = decode(read(p / "manifest.json"))
            manifest["events.jsonl"] = digest(read(log))
            (p / "manifest.json").write_bytes(encode(manifest))
            audit(p)
            with self.subTest(event=event), self.assertRaises(Halt):
                runtime.verify(p, self.src, self.query)

    def test_wrong_directory_id(self):
        p, _ = self.submit("record", "Delivered")
        p.rename(p.with_name("another"))
        with self.assertRaises(Halt):
            runtime.verify(p.with_name("another"), self.src, self.query)

    def test_dispatch_io_failure_is_quarantined(self):
        send = Ledger.send
        def fail(db, channel, sender, dest, event, **details):
            if event == "Delivered":
                raise OSError("write failed")
            send(db, channel, sender, dest, event, **details)
        with patch.object(Ledger, "send", fail), self.assertRaisesRegex(Halt, "quarantined"):
            runtime.submit(self.plant, "pending", self.query, self.src)
        self.assertFalse((self.plant.runs / "pending").exists())

    def test_model_replay(self):
        p, _ = self.submit("record", "Delivered")
        with patch.object(equipment.Classifier, "predict",
                          lambda *_: dict(label="fund", known=1, margin=99)):
            with self.assertRaisesRegex(Halt, "model replay"):
                runtime.verify(p, self.src, self.query)

    def test_conservation_alone_is_insufficient(self):
        swapped = "部署,total\n総務,0\n開発,7\n"
        with patch.dict(engine.TOOLS, sum=("L1", lambda *_: swapped)):
            path, _ = self.submit("swapped")
        evidence = decode(read(path / "evidence.json"))
        self.assertEqual(evidence["properties"]["verdict"], "Pass")
        self.assertEqual(evidence["result"]["verdict"], "Fail")

    def test_below_grade_alternative_never_called(self):
        alt = engine.ALTERNATIVES["sum"]
        wrong = replace(alt, spec=replace(alt.spec, quality="estimate"),
                        run=lambda *_: self.fail("unqualified device"))
        with patch.dict(engine.TOOLS, sum=("L1", timeout)), patch.dict(engine.ALTERNATIVES, sum=wrong):
            _, s = self.submit("unqualified")
            self.assertEqual(s["reason"], "no qualified alternative")
