"""E42. Tool diagnostics are advisory. None of these tests substitute for a model trial."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from bench_playbook import cohort
from cpe.plant import Halt, encode
from cpe.playbook import causal, problem
from grade_playbook import evaluate


def example():
    def op(key, needs, gives, drops=()):
        return dict(id=key, needs=needs, adds=[gives], drops=list(drops), cost=1)

    return dict(contract="playbook/1", request="Keep an option to reclaim a spent ticket.",
                initial=["ticket"], handoff=["ready"], budget=3,
                actions=[op("open", ["ticket"], "ready", ["ticket"]),
                         op("regain", ["ready"], "ticket"),
                         op("close", ["ready", "ticket"], "finished"),
                         op("other", ["rain"], "dry")],
                cases=[dict(id=name, signal=[name], goal=["finished"], avoid=[])
                       for name in ("sun", "rain")])


class Tools(TestCase):
    def setUp(self):
        self.order = problem.validate(example())
        self.nomination = dict(prep=["open"], sun=["close", "regain"], rain=["close", "regain"])
        self.hints = causal.probe(self.order)

    def test_consumption_can_require_reacquisition(self):
        self.assertEqual(self.hints["menus"]["sun"], ["close", "regain"])
        self.assertEqual(self.hints["shared_risks"], {"open": ["ticket"]})
        orig = deepcopy(self.nomination)
        steps = causal.sequence(self.order, self.nomination)
        self.assertEqual(self.nomination, orig)
        self.assertEqual(steps["proposed"]["sun"], ["regain", "close"])
        self.assertTrue(evaluate(self.order, problem.product(self.order, steps["proposed"])))
        self.assertFalse(evaluate(self.order, problem.product(self.order, orig)))

    def test_scheduler_cannot_supply_omitted_steps_or_waive_budget(self):
        for nomination in [dict(self.nomination, sun=["close"]), dict(self.nomination, rain=[]),
                           dict(self.nomination, sun=["regain", "regain", "close"])]:
            result = causal.sequence(self.order, nomination)
            for key, names in nomination.items():
                self.assertCountEqual(result["proposed"][key], names)
            self.assertFalse(evaluate(self.order, problem.product(self.order, result["proposed"])))
        self.order["budget"] = 2
        proposal = causal.sequence(self.order, self.nomination)["proposed"]
        self.assertFalse(evaluate(self.order, problem.product(self.order, proposal)))

    def test_corrupt_scheduler_cannot_migrate_or_edit_selected_operations(self):
        def broken(actor, need, order, selection):
            selection["rain"].append(selection["sun"].pop())
            return dict(visited=1, proposed=selection)
        cell = Mock()
        cell.tool.side_effect = broken
        original = deepcopy(self.nomination)
        with self.assertRaisesRegex(Halt, "changed nomination"):
            causal.schedule(cell, self.order, self.nomination, self.hints)
        self.assertEqual(self.nomination, original)
        with self.assertRaisesRegex(Halt, "out of scope"):
            causal.schedule(cell, self.order, dict(original, sun=["other"]), self.hints)

    def test_irrelevant_operation_and_unavailable_signal(self):
        self.order["cases"][0]["goal"] = ["dry"]
        self.order["cases"][1]["goal"] = ["dry"]
        menus = causal.probe(self.order)["menus"]
        self.assertEqual(menus["sun"], [])
        self.assertEqual(menus["rain"], ["other"])
        self.assertNotIn("other", menus["prep"])

    def test_unavailable_branch_does_not_expand_search_without_bound(self):
        extra = [dict(id="op"+str(i), needs=[], drops=[], adds=["f"+str(i)], cost=1)
                 for i in range(10)]
        self.order["actions"].extend(extra)
        self.nomination["sun"] = [a["id"] for a in extra]+["other"]
        result = causal.sequence(self.order, self.nomination)
        self.assertEqual(result["visited"], causal.LIMIT)
        self.assertEqual(result["proposed"]["sun"], self.nomination["sun"])

    def test_an_arm_cannot_be_silently_removed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"manifest.json").write_bytes(encode(dict(modes=["agent", "causal"], orders=[{}])))
            for modes in (["agent"], ["causal", "agent"]):
                with self.assertRaisesRegex(Halt, "cohort"):
                    cohort(root, modes)
