"""Experiment C. Injected control tests only. No samples for A or B."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cpe.plant import Halt, Ledger, Plant, audit, decode, encode, read, version
from cpe.generative import equipment, grouping, planning, runtime, verify
from cpe.generative.llama import Local

SPLIT = dict(owners=dict(size="A", negative="A", total="B"), gate="inspect")
BODY = ("    return {'size': len(values), 'negative': sum(v < 0 for v in values)}",
        "    return {'total': sum(values)}")
WRONG = "    return {'total': 9}"


class Inject:
    profile = {"id": "fixture"}

    def __init__(self, replies):
        self.replies = iter(replies)

    def count(self, message, timeout):
        return 100

    def generate(self, message, limit, seed, timeout):
        result = next(self.replies)
        return dict(text=result if isinstance(result, str) else json.dumps(result),
                    input=100, output=10, seed=seed, prompt=version(Local().prompt(message)))


class GraphControl(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.plant = Plant(self.root/"test")
        self.order = decode(read(Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"))
        self.source = self.root/"task.json"

    def produce(self, replies, status, name="sample", route="partition"):
        self.source.write_bytes(encode(self.order))
        stats = runtime.submit(self.plant, name, self.order["request"], self.source,
                               Inject(replies), route=route)
        self.assertEqual(stats["status"], status, stats)
        path = self.plant.lookup(name)
        manifest = audit(path)
        for file in ("delivery.zip", "permit.json"):
            self.assertEqual(file in manifest, status == "Delivered")
        return path, stats, [decode(row) for row in read(path/"events.jsonl").splitlines()]

    def test_coverage_granularity_and_authority(self):
        fields = self.order["interface"]["fields"]
        for plan in [dict(SPLIT, owners={}), dict(SPLIT, gate="skip"), dict(SPLIT, attempts=5),
                     dict(SPLIT, owners=dict.fromkeys(fields, "A")),
                     dict(SPLIT, owners=dict(zip(fields, "ABC"))),
                     dict(SPLIT, owners=dict(SPLIT["owners"], extra="A")),
                     dict(SPLIT, owners=dict(SPLIT["owners"], total="shell"))]:
            with self.assertRaises(Halt):
                grouping.groups(plan, fields)
        self.assertEqual(len(grouping.groups(
            dict(SPLIT, owners=dict(SPLIT["owners"], mean="C")), [*fields, "mean"])), 3)
        path, stats, events = self.produce([{}, {}], "Exhausted")
        self.assertEqual((stats["rejected"], stats["calls"], stats["tools"]), (2, 2, 0))
        self.assertFalse((path/"g2.json").exists())

    def test_rejected_plan_corrected_before_execution(self):
        path, stats, events = self.produce([dict(SPLIT, budget=1000), SPLIT, *BODY], "Delivered")
        self.assertEqual(stats["plan_calls"], 2)
        self.assertEqual(sum(e["event"] == "g2" for e in events), 1)
        self.assertEqual(decode(read(path/"g2.json"))["proposal"], SPLIT)

    def test_one_stage_repaired_sibling_retained(self):
        path, stats, events = self.produce([SPLIT, BODY[0], WRONG, BODY[1]], "Delivered")
        self.assertEqual([e["details"]["node"] for e in events if e["event"] == "Inference"],
                         ["plan", "part_1", "part_2", "part_2"])
        g3 = decode(read(path/"g3.json"))["lineage"]
        self.assertEqual(g3["compose"]["parents"], {n: g3[n]["output"] for n in ("part_1", "part_2")})
        self.assertEqual(stats["repairs"], 1)
        self.assertEqual(decode(read(path/"instance.json"))["nodes"],
                         dict.fromkeys(["part_1", "part_2", "compose", "qa"], "Accepted"))
        self.assertNotIn("part_1", json.dumps(decode(read(path/"g1.json"))["functions"]))
        self.assertIn("sum(values)", verify.check(path, runtime.Inputs(self.source),
                                                  self.order["request"], Inject.profile))

    def test_unresolved_work_referred_without_rewriting_graph(self):
        path, stats, events = self.produce([SPLIT, BODY[0], WRONG, WRONG], "Exhausted")
        report, = [e for e in events if e["event"] == "ReviewGraph"]
        self.assertEqual((report["sender"], report["to"]), ("L2", "L3"))
        self.assertEqual(report["details"]["accepted"], ["part_1"])
        self.assertEqual(report["details"]["g2"], version(decode(read(path/"g2.json"))))
        self.assertFalse((path/"g3.json").exists())

    def test_changed_assembly_in_designer_rejected_before_dispatch(self):
        design = planning.design
        def foreign(*args):
            plan = design(*args)
            plan["steps"]["compose"]["deps"].pop()
            plan["adapter"] = "pass"
            return plan
        with patch.object(planning, "design", foreign):
            path, stats, events = self.produce([SPLIT], "Blocked")
        self.assertEqual(stats["calls"], 1)
        self.assertFalse((path/"g2.json").exists())

    def test_dependency_and_contract_input(self):
        self.produce([], "Blocked", "wrong", route="compiled")
        self.order["interface"]["tests"][0]["expected"].pop("size")
        self.produce([], "Blocked", "bad")
        step = dict(name="unit", args=["x"], spec="Identity", uses=["absent"],
                    tests=[dict(args=[4], expected=4)])
        self.order = dict(request="Echo", functions=[step])
        self.produce([], "Blocked", "missing", "compiled")
        step["uses"] = ["unit"]
        self.produce([], "Blocked", "cycle", "compiled")
        step["uses"] = []
        path, stats, events = self.produce(["    return x"], "Delivered", "direct", "compiled")
        self.assertEqual(stats["plan_calls"], 0)
        self.assertIsNone(decode(read(path/"g2.json"))["proposal"])

    def test_changed_persisted_definition_and_evidence(self):
        send = Ledger.send
        for event, file in (("StageAccepted", "g2.json"), ("ProductAccepted", "evidence.json")):
            def mutate(db, channel, sender, to, kind, **details):
                send(db, channel, sender, to, kind, **details)
                if kind == event:
                    (db.path/file).write_bytes(b"{}")
            with patch.object(Ledger, "send", mutate):
                path, stats, events = self.produce([SPLIT, *BODY], "Blocked", event.lower())
            self.assertIn("changed ", stats["reason"])
            self.assertFalse(any(e["event"] == "Permitted" for e in events))

    def test_qa_has_veto_after_all_steps(self):
        denial = dict(verdict="Inconclusive", checked=0, errors=["injected"])
        with patch.object(equipment, "public_api", return_value=denial):
            path, stats, events = self.produce([SPLIT, *BODY], "Blocked")
        self.assertEqual(stats["reason"], "QA denied")
        self.assertEqual(decode(read(path/"evidence.json"))["result"], denial)
        self.assertTrue((path/"g3.json").exists())

    def test_valid_but_substituted_proposal_blocked_at_l3(self):
        design = planning.design
        def substitution(meter, request, specs, route, api):
            design(meter, request, specs, route, api)
            alternate = dict(SPLIT, owners=dict(SPLIT["owners"], negative="B"))
            return planning.approve(route, alternate, specs, api, meter.bank, 1)
        with patch.object(planning, "design", substitution):
            path, stats, events = self.produce([SPLIT], "Blocked")
        self.assertEqual(stats["reason"], "substituted proposal")
        self.assertFalse((path/"g2.json").exists())

    def test_dispatch_work_and_composition_replay(self):
        path, stats, events = self.produce([SPLIT, *BODY], "Delivered")
        for event in ("dispatch", "work", "Composed"):
            copy = json.loads(json.dumps(events))
            record = next(e for e in copy if e["event"] == event)
            if event == "Composed":
                copy.remove(record)
                copy.insert(2, record)
                for i, e in enumerate(copy, 1):
                    e["seq"] = i
            else:
                record["details"]["plan" if event == "dispatch" else "limit"] = 19
            (path/"events.jsonl").write_bytes(b"".join(json.dumps(e).encode()+b"\n" for e in copy))
            with self.assertRaises(Halt):
                verify.check(path, runtime.Inputs(self.source), self.order["request"], Inject.profile)

    def test_total_size_applies_to_linked_module(self):
        padding = " # " + "x"*12500
        path, stats, events = self.produce([SPLIT, *(x+padding for x in BODY)], "Blocked")
        self.assertEqual(stats["reason"], "module size")
        self.assertFalse((path/"g3.json").exists())

    def test_reference_model_interlock(self):
        from compare_e6 import ReferenceModel
        from types import SimpleNamespace
        class OtherHalt(Exception):
            pass
        model = Inject([])
        adapter = ReferenceModel(model, SimpleNamespace(Halt=OtherHalt))
        with patch.object(model, "generate", side_effect=Halt("model or context")):
            with self.assertRaises(OtherHalt):
                adapter.generate(None, 0, 0, 0)
