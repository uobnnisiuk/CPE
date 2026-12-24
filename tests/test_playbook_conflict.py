"""E44 control, isolated from production evidence and selection trials."""
from copy import deepcopy
from unittest import TestCase

from cpe.plant import Halt
from cpe.playbook import causal, conflict, intent, problem
from grade_playbook import evaluate
from test_playbook_causal import example


class Conflicts(TestCase):
    def setUp(self):
        o = example()
        o["initial"].append("held")
        o["handoff"] = ["held"]
        self.order = problem.validate(o)
        options = intent.board(o)
        self.assertEqual(options["questions"], {})
        original = intent.link(o, options, {})["proposed"]
        prep = problem.simulate(o, "prep", original["prep"], None)
        self.prior = dict(proposed=original, states=dict(prep="Accepted", rain="Rejected", sun="Rejected"),
                          observations=dict(prep=prep))
        self.report = conflict.inspect(o, self.prior)

    def assess(self, proposed):
        scheduled = causal.sequence(self.order, proposed)["proposed"]
        return evaluate(self.order, problem.product(self.order, scheduled))

    def test_spent_fact_may_have_a_supplier_within_a_phase(self):
        self.assertFalse(self.assess(self.prior["proposed"]))
        fields = conflict.edits(self.prior, self.report)
        self.assertEqual(set(fields), {"sun", "rain"})
        before = deepcopy(self.prior)
        self.assertTrue(self.assess(conflict.apply(self.prior, self.report, dict.fromkeys(fields, "add_regain"))))
        self.assertFalse(self.assess(conflict.apply(self.prior, self.report, dict.fromkeys(fields, "remove_open"))))
        self.assertEqual(before, self.prior)

    def test_only_marked_scope_and_enumerated_edits(self):
        for choice in (dict(sun="add_regain"), dict(rain="add_regain", sun="remove_close"),
                       dict(rain="add_regain", sun="add_other"), dict(prep="add_regain"), {},
                       dict(sun=[], rain="remove_open")):
            with self.assertRaises(Halt):
                conflict.apply(self.prior, self.report, choice)
        self.prior["states"]["sun"] = "Accepted"
        self.assertNotIn("sun", conflict.inspect(self.order, self.prior)["alerts"])
        with self.assertRaises(Halt):
            conflict.apply(self.prior, self.report, dict(sun="add_regain", rain="add_regain"))

    def test_detect_competing_consumption_without_removing_anything(self):
        self.order["actions"].append(dict(id="spend", needs=["ticket"], adds=["stub"],
                                          drops=["ticket"], cost=1))
        self.prior["proposed"]["rain"].append("spend")
        report = conflict.inspect(self.order, self.prior)
        alert = report["alerts"]["rain"]["conflicts"][0]
        self.assertEqual((alert["demand"], alert["supply_bound"]), (2, 1))
        self.assertIn("remove_spend", conflict.edits(self.prior, report)["rain"])
        self.assertIn("spend", self.prior["proposed"]["rain"])
