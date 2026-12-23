"""Injected controller tests only. No model server, private traces or benchmark grades."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cpe.generative import equipment, history, planning, plugins, rollouts, runtime, verify
from cpe.plant import Halt, Plant, audit, decode, read
from test_graph_e6 import Inject
from test_plugins_e7 import FIRST, GOOD, installed


GUIDE = plugins.Selection(optimizer="guide")
SAMPLE = plugins.Selection(optimizer="sample")
WORSE = "    return {}"


def details(events, name):
    return [e["details"] for e in events if e["event"] == name]


class Policy(unittest.TestCase):
    def test_wrong_slot_or_policy(self):
        for choice in (plugins.Selection(graph="guide"), plugins.Selection("aider", "sample")):
            with self.assertRaises(Halt):
                plugins.manifest(choice)
        for key, value in (("threshold", 0.2), ("batch", 3), ("library", "other"),
                           ("dependency", ["dspy", "unknown"])):
            record = plugins.manifest(GUIDE)
            record["slots"]["optimizer"][key] = value
            with self.assertRaises(Halt):
                plugins.restore(record)

    def test_require_offline_environment(self):
        with patch.dict(os.environ, LITELLM_LOCAL_MODEL_COST_MAP="False"):
            with self.assertRaisesRegex(Halt, "offline"):
                plugins.ready(SAMPLE)


@unittest.skipUnless(installed("dspy", rollouts.RELEASE)
                     and os.getenv("LITELLM_LOCAL_MODEL_COST_MAP") == "True"
                     and not os.getenv("LITELLM_MODEL_COST_MAP_URL"), "optional offline DSPy")
class Candidates(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.store = Plant(Path(area.name)/"test")
        self.path = Path(__file__).resolve().parents[1]/"examples/e6/pilot.json"
        self.order = decode(read(self.path))
        self.query = self.order["request"]

    def submit(self, replies, status, *, choice=GUIDE, name="test", route="single"):
        stats = runtime.submit(self.store, name, self.query, self.path, Inject(replies),
                               selection=choice, route=route)
        self.assertEqual(stats["status"], status, stats)
        path = self.store.lookup(name)
        files = audit(path)
        for file in ("delivery.zip", "permit.json"):
            self.assertEqual(file in files, status == "Delivered")
        if status == "Delivered":
            verify.check(path, runtime.Inputs(self.path), self.query, Inject.profile)
        events = [decode(line) for line in read(path/"events.jsonl").splitlines()]
        return path, stats, events

    def test_early_stop_and_tie(self):
        _, stats, events = self.submit([GOOD], "Delivered", choice=SAMPLE)
        self.assertEqual((stats["calls"], stats["tools"]), (1, 2))
        self.assertEqual(details(events, "Selection")[0]["rewards"], [1.0])
        _, stats, events = self.submit([FIRST]*3, "Exhausted", choice=SAMPLE, name="tie")
        self.assertEqual(stats["calls"], 3)
        winner, = details(events, "FinalChoice")
        self.assertEqual((winner["winner"], len(set(winner["rewards"]))), (1, 1))
        self.assertTrue(0 < winner["rewards"][0] < 1)
        self.assertTrue(details(events, "Assessment")[-1]["decision"]["identical"])
        self.assertFalse(details(events, "StageAccepted"))

    def test_repair_uses_selected_basis_and_replay_binds_choices(self):
        path, stats, events = self.submit([FIRST, WORSE, GOOD], "Delivered")
        outputs = [d["output"] for d in details(events, "Generated")]
        selected, = details(events, "Selection")
        self.assertEqual((selected["winner"], selected["output"]), (1, outputs[0]))
        self.assertGreater(*selected["rewards"])
        command = details(events, "Repair")[-1]
        self.assertEqual((command["strategy"], command["basis"], command["previous"]),
                         ("guide", outputs[0], outputs[1]))
        calls = [d["message"] for d in details(events, "Inference")]
        self.assertEqual([m["temperature"] for m in calls], [0.35, 0.8, 0.35])
        self.assertIn(FIRST, calls[-1]["text"])
        self.assertNotIn(WORSE, calls[-1]["text"])
        self.assertIn("first_mismatch", calls[-1]["text"])
        self.assertEqual(details(events, "FinalChoice")[0]["winner"], 3)
        plan = decode(read(path/"g2.json"))
        specs = planning.intake(self.order, self.query)

        def replay(trace):
            history.validate_history(path, trace, stats, specs, self.query, plan,
                                     "bound-v2", self.order["interface"])

        replay(events)
        for kind, key, value in (("Selection", "winner", 2), ("Repair", "basis", outputs[1]),
                                 ("FinalChoice", "rewards", [1.0]), ("Inference", "message", calls[0])):
            with self.subTest(event=kind):
                trace = deepcopy(events)
                details(trace, kind)[-1][key] = value
                with self.assertRaises(Halt):
                    replay(trace)

    def test_partition_and_wrong_revision_never_call_model(self):
        _, stats, _ = self.submit([], "Blocked", route="partition")
        self.assertEqual((stats["calls"], stats["reason"]), (0, "candidate contract"))
        with patch.object(rollouts, "SOURCE", "mismatch"):
            _, stats, _ = self.submit([], "Blocked", name="mismatch")
            self.assertEqual((stats["calls"], stats["reason"]), (0, "DSPy revision"))

    def test_stop_after_first_result_cannot_be_retried(self):
        diagnose = equipment.diagnose

        def stop(*args):
            result = diagnose(*args)
            self.store.stop_file.touch()
            return result

        with patch.object(equipment, "diagnose", stop):
            _, stats, _ = self.submit([FIRST], "Blocked")
            self.assertEqual((stats["calls"], stats["reason"]), (1, "GOV stop"))

    def test_only_meter_may_retry_equipment_outage(self):
        with patch.object(Inject, "generate", side_effect=TimeoutError):
            _, stats, events = self.submit([], "Blocked", choice=SAMPLE)
            self.assertEqual((stats["calls"], stats["recoveries"]), (2, 1))
            self.assertEqual(stats["reason"], "equipment unavailable")
            self.assertFalse(details(events, "Selection"))

    def test_token_limit_is_not_a_bad_candidate(self):
        with patch.object(Inject, "count", return_value=10000):
            _, stats, events = self.submit([], "Exhausted")
            self.assertEqual((stats["calls"], stats["reason"]), (1, "token budget"))
            self.assertFalse(details(events, "Generated"))

    def test_independent_qa_vetoes_full_reward(self):
        with patch.object(equipment, "public_api",
                          return_value=dict(verdict="Inconclusive", errors=["outage"], checked=0)):
            _, stats, events = self.submit([GOOD], "Blocked")
            self.assertEqual(details(events, "FinalChoice")[0]["rewards"], [1.0])
            self.assertEqual(stats["reason"], "QA denied")
