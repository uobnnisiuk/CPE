"""Condition choices are advisory, bounded, and cannot waive QA."""
from copy import deepcopy
from unittest import TestCase

from cpe.plant import Halt
from cpe.playbook import causal, intent, problem
from grade_playbook import evaluate


def new_order():
    def route(name, needs, adds, drops=()):
        return dict(id=name, needs=needs, adds=adds, drops=list(drops), cost=1)

    return problem.validate(dict(contract="playbook/1", request="Post notices after review.",
        initial=["raw", "stamp"], handoff=["ready"], budget=4,
        actions=[route("plan", ["raw"], ["ready"]),
                 route("easy", ["stamp"], ["label"], ["stamp"]),
                 route("type", ["ready"], ["label"]),
                 route("send", ["label", "stamp"], ["done"]),
                 route("erase", ["raw"], ["clean"], ["raw"])],
        cases=[dict(id=k, signal=[k], goal=["done"], avoid=["raw"]) for k in ("in", "out")]))


class Means(TestCase):
    def setUp(self):
        self.order = new_order()
        self.board = intent.board(self.order)
        self.good = {"1_make_label": "type", "2_make_label": "type"}

    def assess(self, answers):
        record = intent.link(self.order, self.board, answers)
        selected = intent.check(self.board, answers, record)
        policy = causal.sequence(self.order, selected)["proposed"]
        return evaluate(self.order, problem.product(self.order, policy))

    def test_competing_choices_for_intermediate_goals_are_not_solved_for_the_model(self):
        self.assertEqual(set(self.board["questions"]), self.good.keys())
        self.assertTrue(self.assess(self.good))
        for key in self.good:
            self.assertFalse(self.assess({**self.good, key: "easy"}))
        with self.assertRaises(Halt):
            self.assess({**self.good, "1_make_label": "erase"})

    def test_dishonest_linker_cannot_insert_an_alternative(self):
        record = intent.link(self.order, self.board, self.good)
        for source in ("unique", "nomination"):
            corrupt = deepcopy(record)
            entry = next(r for r in corrupt["trace"] if r.get("action") == "type")
            entry.update(source=source, action="easy")
            with self.assertRaisesRegex(Halt, "unsupported choice"):
                intent.check(self.board, self.good, corrupt)
        record["proposed"]["out"].append("easy")
        with self.assertRaisesRegex(Halt, "missing support links"):
            intent.check(self.board, self.good, record)

    def test_forced_completion_and_infeasible_are_different(self):
        self.order["actions"].pop(1)
        self.board = intent.board(self.order)
        self.assertEqual(self.board["questions"], {})
        self.assertTrue(self.assess({}))
        self.order["actions"].pop()
        self.board = intent.board(self.order)
        self.assertFalse(self.assess({}))
