"""Installer-owned checks. Only the model is simulated, never the QA verdict."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.generative import planning, plugins, relations, runtime, synthesis, verify
from cpe.generative.llama import Local
from cpe.plant import Halt, Ledger, Plant, audit, decode, digest, encode, read, version
from test_graph_e6 import Inject
from test_synthesis import ORDER, TERMS


def case(xs):
    return dict(args=[xs], expected=dict(size=len(xs), total=sum(xs), negative=sum(x < 0 for x in xs)))


class Supplement(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        root = Path(area.name)
        self.plant = Plant(root)
        self.source, self.qa = root/"order.json", root/"approval.json"
        self.order = decode(read(ORDER))
        # Sum and maximum agree on the pilot's two examples and these three.
        self.order["interface"]["tests"].extend(map(case, [[3], [-2], [0, 4, 0]]))
        self.source.write_bytes(encode(self.order))
        self.order = decode(read(self.source))
        self.rows = [case([987, 5])] + [case([x, x-2, -4]) for x in range(11)]
        self.record = dict(contract="examples/1", attachment=digest(read(self.source)), policy=self.rows)
        self.qa.write_bytes(encode(self.record))
        self.approval = digest(read(self.qa))

    def submit(self, terms, delivered=False):
        model = Inject([terms])
        model.profile = Local("q40").profile
        result = runtime.submit(self.plant, "run", self.order["request"], self.source, model,
                                selection=plugins.Selection(harness="replan"),
                                assurance=self.qa, expected_assurance=self.approval)
        self.path = self.plant.lookup("run")
        files = audit(self.path)
        self.assertEqual(result["status"], "Delivered" if delivered else "Blocked", result)
        for file in ("delivery.zip", "gate.json", "permit.json"):
            self.assertEqual(file in files, delivered)
        self.events = [decode(row) for row in read(self.path/"events.jsonl").splitlines()]
        for kind in ("Permitted", "Delivered"):
            self.assertEqual(sum(e["event"] == kind for e in self.events), int(delivered))
        return result

    def test_false_fit_cannot_use_qa_as_replanning_feedback(self):
        result = self.submit(dict(TERMS, total="max(values)"))
        self.assertEqual(result["reason"], "QA denied")
        self.assertEqual((result["calls"], result["tools"], result["repairs"]), (1, 2, 0))
        inference, = [e for e in self.events if e["event"] == "Inference"]
        self.assertEqual(inference["to"], "L3")
        self.assertEqual(inference["details"]["message"],
                         synthesis.prompt(self.order, list(self.order["interface"]["fields"]), ""))
        local, qa = [e for e in self.events if e["event"] == "Tested"]
        self.assertEqual((local["to"], local["details"]["result"]["verdict"]), ("L1", "Pass"))
        self.assertEqual(local["details"]["cases"], version(planning.external_functions(self.order)))
        self.assertEqual((qa["to"], qa["details"]["result"]["verdict"]), ("QA", "Fail"))
        self.assertEqual(qa["details"]["cases"], version(relations.supplement(self.order, self.rows)))
        self.assertFalse(any(e["to"] == "L3" or e["event"] in ("ReviewGraph", "Alternatives")
                             for e in self.events if e["seq"] > qa["seq"]))
        self.assertEqual(decode(read(self.path/"evidence.json"))["result"], qa["details"]["result"])

    def test_approved_checks_bound_to_goal_graph_evidence_and_replay(self):
        self.submit(TERMS, delivered=True)
        expected = planning.external_functions(self.order)
        expected[0]["tests"].extend(self.rows)
        criterion = dict(contract="examples/1", approval=self.approval, count=17, checks=version(expected))
        g1 = decode(read(self.path/"g1.json"))
        self.assertEqual(g1["functions"], planning.external_functions(self.order))
        self.assertEqual(g1["ac"][-1], criterion)
        revision, = decode(read(self.path/"g2.json"))["revisions"]
        self.assertEqual(revision["acceptance"], g1["ac"])
        evidence = decode(read(self.path/"evidence.json"))
        self.assertEqual(evidence["checks"], criterion["checks"])
        self.assertEqual(evidence["result"], dict(verdict="Pass", checked=17, errors=[]))
        self.assertEqual(decode(read(self.path/"gate.json"))["evidence"], version(evidence))
        args = (self.path, self.source, self.order["request"])
        self.assertEqual(verify.verify(*args, self.qa)["status"], "Verified")
        with self.assertRaises(Halt):
            verify.verify(*args)
        self.qa.write_bytes(encode(dict(self.record, policy=self.rows[::-1])))
        with self.assertRaises(Halt):
            verify.verify(*args, self.qa)

    def test_unapproved_replacement_stopped_before_intake(self):
        self.qa.write_bytes(encode(dict(self.record, policy=self.rows[::-1])))
        result = self.submit(TERMS)
        self.assertEqual((result["reason"], result["calls"]), ("changed QA contract", 0))

    def test_wrong_order_binding_keeps_model_idle(self):
        self.qa.write_bytes(encode(dict(self.record, attachment="0"*64)))
        self.approval = digest(read(self.qa))
        result = self.submit(TERMS)
        self.assertEqual((result["reason"], result["calls"]), ("unbound QA contract", 0))

    def test_changed_checks_after_inspection_interlock_before_gate(self):
        send = Ledger.send

        def change(db, channel, sender, to, event, **details):
            send(db, channel, sender, to, event, **details)
            if event == "Inspected":
                self.assertTrue(details["pass_all"])
                self.qa.write_bytes(encode(dict(self.record, policy=self.rows[::-1])))

        with patch.object(Ledger, "send", change):
            self.assertEqual(self.submit(TERMS)["reason"], "stale assurance")

    def test_disjoint_complete_and_in_domain(self):
        row = self.rows[0]
        for replacement in (self.rows[1], self.order["interface"]["tests"][0], dict(row, extra=1),
                            dict(row, expected={"size": 2}), dict(row, expected=dict(row["expected"], size=True)),
                            dict(row, expected=dict(row["expected"], total=10**12+1)),
                            dict(row, args=[[1001]]), dict(row, args=[[0]*33]), dict(row, args=[[False]]),
                            dict(row, args=[[], 1])):
            with self.subTest(replacement=replacement), self.assertRaises(Halt):
                relations.supplement(self.order, [replacement] + self.rows[1:])
        for rows in (self.rows[:-1], self.rows+[case([32])], None):
            with self.assertRaises(Halt):
                relations.supplement(self.order, rows)
        cases = relations.supplement(self.order, self.rows)[0]["tests"]
        cases[5]["args"][0].clear()
        self.assertEqual(self.rows[0], case([987, 5]))
