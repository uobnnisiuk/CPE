"""Injected controller tests. No injected reply enters the production comparisons."""
from importlib import metadata
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cpe.generative import aider_edit, equipment, history, planning, plugins, runtime, verify, workflow
from cpe.plant import Halt, Plant, audit, decode, encode, read, version
from test_graph_e6 import Inject


def installed(package, release):
    try:
        return metadata.version(package) == release
    except metadata.PackageNotFoundError:
        return False


FIELD = plugins.Selection(optimizer="field")
EDIT = plugins.Selection(harness="aider")
GRAPH = plugins.Selection(graph="networkx")
FIRST = "    return {'size': len(values), 'total': 0, 'negative': sum(v < 0 for v in values)}"
GOOD = FIRST.replace("'total': 0", "'total': sum(values)")
CHANGE = FIRST+"\n=======\n"+GOOD+"\n>>>>>>> REPLACE"


class Exchange(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.store = Plant(Path(area.name)/"plant")
        self.path = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"
        self.query = decode(read(self.path))["request"]
        self.spec, = planning.intake(decode(read(self.path)), self.query).values()

    def submit(self, choice, replies, status, name="exchange"):
        summary = runtime.submit(self.store, name, self.query, self.path, Inject(replies),
                                 selection=choice)
        self.assertEqual(summary["status"], status, summary)
        path = self.store.lookup(name)
        files = audit(path)
        self.assertEqual(status == "Delivered", "delivery.zip" in files)
        self.assertEqual(status == "Delivered", "permit.json" in files)
        if status == "Delivered":
            verify.check(path, runtime.Inputs(self.path), self.query, Inject.profile)
        events = list(map(decode, read(path/"events.jsonl").splitlines()))
        return path, summary, events

    def test_unknown_selection_and_slot_confusion(self):
        for i, choice in enumerate([plugins.Selection(graph="aider"),
                                    plugins.Selection(harness="pkg.exec"), {"graph": "serial"}]):
            path, summary, _ = self.submit(choice, [], "Blocked", "bad"+str(i))
            self.assertFalse((path/"g2.json").exists())
            self.assertEqual(summary["calls"], 0)
        row = plugins.manifest(FIELD)
        row["slots"]["optimizer"]["build"] = "new"
        with self.assertRaises(Halt):
            plugins.restore(row)

    def test_order_cannot_set_plugins(self):
        obj = decode(read(self.path))
        self.path = self.store.root/"untrusted.json"
        self.path.write_bytes(encode(dict(obj, plugins=plugins.manifest(EDIT))))
        self.submit(plugins.Selection(), [], "Blocked")

    def test_missing_dependency_no_fallback(self):
        with patch.object(metadata, "distribution", side_effect=metadata.PackageNotFoundError):
            for choice in (FIELD, GRAPH):
                path, stats, _ = self.submit(choice, [], "Blocked", choice.graph)
                self.assertFalse((path/"g2.json").exists())
                self.assertEqual(stats["calls"], 0)

    def test_driver_return_cannot_bypass_local_test(self):
        with patch.object(plugins, "trials", return_value=GOOD):
            _, stats, _ = self.submit(plugins.Selection(), [], "Blocked")
            self.assertEqual(stats["reason"], "unverified loop return")

    def test_execution_does_not_read_mutable_planner_choice(self):
        original = planning.design
        def swap(meter, *args):
            meter.choice = FIELD
            return original(meter, *args)
        with patch.object(planning, "design", swap):
            path, stats, _ = self.submit(EDIT, [FIRST, CHANGE], "Delivered")
            self.assertEqual(decode(read(path/"g2.json"))["plugins"], plugins.manifest(EDIT))

    def test_designer_cannot_downgrade_loop(self):
        original = planning.design

        def swap(meter, *args):
            plan = original(meter, *args)
            meter.loop = "e4"
            return plan

        with patch.object(planning, "design", swap):
            _, stats, _ = self.submit(EDIT, [], "Blocked")
            self.assertEqual(stats["reason"], "unauthorized loop")

    def test_swallowed_termination_does_not_renew_permission(self):
        def driver(choice, limit, attempt):
            self.assertIsNone(attempt())
            with self.assertRaisesRegex(Halt, "repair stalled"):
                attempt()
            return attempt()

        with patch.object(plugins, "trials", driver):
            _, stats, _ = self.submit(plugins.Selection(), [FIRST, FIRST, GOOD], "Blocked")
            self.assertEqual(stats["calls"], 2)
            self.assertEqual(stats["reason"], "trial not authorized")

    def test_unique_full_lines_and_atomic_rejection(self):
        text = "def f(x):\n    x += 1\n    x += 1\n    x += 1\n"
        change = "    x += 1\n    x += 1\n=======\n    x += 3\n>>>>>>> REPLACE"
        self.assertFalse(aider_edit.apply(text, change))
        self.assertFalse(aider_edit.apply(text, "def f(x):\n=======\npass\n>>>>>>> REPLACE"))
        self.assertFalse(aider_edit.apply("def f(values):\n"+FIRST+"\n",
                                          CHANGE+"\n<<<<<<< SEARCH\nmissing\n=======\n>>>>>>> REPLACE"))

    def test_edit_and_closed_rejection(self):
        path, summary, events = self.submit(EDIT, [FIRST, CHANGE], "Delivered")
        self.assertEqual([e["details"]["edit"] for e in events if e["event"] == "Generated"],
                         ["none", "applied"])
        self.assertEqual(summary["repairs"], 1)
        _, stats, events = self.submit(EDIT, [FIRST, "invalid patch"], "Exhausted", "reject")
        self.assertEqual(stats["calls"], 2)
        self.assertTrue(any(e["details"].get("edit") == "rejected" for e in events))

    def test_stale_lineage_and_trace_substitution(self):
        path, _, events = self.submit(EDIT, [FIRST, CHANGE], "Delivered")
        plan = decode(read(path/"g2.json"))
        # An earlier failed call must never be recorded as the accepted version.
        original = read(path/"g3.json")
        for bad in (0, 1, True):
            row = decode(read(path/"g3.json"))
            row["lineage"][self.spec["name"]]["call"] = bad
            (path/"g3.json").write_bytes(encode(row))
            amended = json.loads(json.dumps(events))
            next(e for e in amended if e["event"] == "g3")["details"]["sha256"] = version(row)
            (path/"events.jsonl").write_text("".join(json.dumps(e)+"\n" for e in amended))
            with self.assertRaisesRegex(Halt, "wrong generation call"):
                verify.check(path, runtime.Inputs(self.path), self.query, Inject.profile)
        (path/"g3.json").write_bytes(original)
        for kind in ("PluginSet", "Defect", "Generated", "Repair"):
            mutated = json.loads(json.dumps(events))
            item = next(e for e in mutated if e["event"] == kind)
            if kind in ("PluginSet", "Repair"):
                item["sender"] = "L0"
            else:
                mutated.remove(item)
            with self.assertRaises(Halt):
                history.validate_history(path, mutated, decode(read(path/"summary.json")),
                    {self.spec["name"]: self.spec}, self.query, plan, "bound-v2")

    def test_best_candidate_cannot_pass_or_change_the_contract(self):
        stage = workflow.Episode(FIELD)
        previous = "def overview(values):\n"+FIRST+"\n"
        result = equipment.diagnose(previous, [self.spec])
        _, note = stage.observe(result, [self.spec], previous, 1, 3, {})
        self.assertEqual(note["action"], "retain")
        worse = "def overview(values):\n    return {}\n"
        result = equipment.diagnose(worse, [self.spec])
        _, decision = stage.observe(result, [self.spec], worse, 2, 3, {})
        feedback = stage.repair(result, worse, "", self.spec)
        self.assertEqual(decision["incumbent"]["target"], version(previous))
        self.assertEqual(feedback["source"], previous)
        self.assertEqual(feedback["command"]["previous"], version(worse))
        self.assertEqual(feedback["command"]["basis"], version(previous))
        self.assertEqual(stage.observe(result, [self.spec], worse, 3, 3, {})[1]["action"], "limit")
        result["cells"] *= 2
        with self.assertRaises(Halt):
            workflow.Episode(FIELD).observe(result, [self.spec], worse, 1, 3, {})

    @unittest.skipUnless(installed("tenacity", "9.1.2"), "optional tenacity")
    def test_tenacity_does_not_repeat_equipment_fault_or_cancel(self):
        for error in (Halt("stop"), TimeoutError()):
            calls = []
            def fail():
                calls.append(1)
                raise error
            with self.assertRaises(type(error)):
                plugins.trials(FIELD, 3, fail)
            self.assertEqual(calls, [1])
        calls = []
        with self.assertRaises(Halt):
            plugins.trials(FIELD, 2, lambda: calls.append(1))
        self.assertEqual(len(calls), 2)

    @unittest.skipUnless(installed("tenacity", "9.1.2"), "optional tenacity")
    def test_stop_before_repair(self):
        test = equipment.diagnose
        def stop(source, checks):
            result = test(source, checks)
            self.store.stop_file.touch()
            return result
        with patch.object(equipment, "diagnose", stop):
            _, stats, _ = self.submit(FIELD, [FIRST], "Blocked")
            self.assertEqual(stats["calls"], 1)

    @unittest.skipUnless(installed("tenacity", "9.1.2") and installed("networkx", "3.7"),
                         "both optional dependencies")
    def test_composition_preserves_qa_veto(self):
        choice = plugins.Selection("aider", "field", "networkx")
        self.submit(choice, [FIRST, CHANGE], "Delivered")
        with patch.object(equipment, "public_api",
                          return_value=dict(verdict="Inconclusive", errors=["outage"], checked=0)):
            path, stats, _ = self.submit(choice, [FIRST, CHANGE], "Blocked", "qa")
            self.assertTrue((path/"evidence.json").exists())
            self.assertEqual(stats["reason"], "QA denied")
