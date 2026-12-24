"""Offline adjudication fixtures. No producer, production checker or evaluation cohort."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

import grade_playbook as grade


def example():
    return dict(
        contract="playbook/1", request="Route the café booking after confirmation.",
        initial=["request"], handoff=["held"], budget=4,
        actions=[
            dict(id="record", needs=["request"], adds=["held", "open"], drops=["request"], cost=1),
            dict(id="audit", needs=["held"], adds=["noted"], drops=[], cost=1),
            dict(id="confirm", needs=["open", "available"], adds=["booked"], drops=["open"], cost=2),
            dict(id="release", needs=["open"], adds=["released"], drops=["open"], cost=1)],
        cases=[
            dict(id="ok", signal=["available"], goal=["noted", "booked"], avoid=["request", "open"]),
            dict(id="wait", signal=[], goal=["released", "noted"], avoid=["booked", "open"])])


def policy(order):
    raw = (json.dumps(order, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    return dict(contract="policy/1", order=sha256(raw).hexdigest(), prep=["record"],
                branches={"ok": ["confirm", "audit"], "wait": ["audit", "release"]})


class OfflinePolicyTests(TestCase):
    def setUp(self):
        self.order = example()
        self.policy = policy(self.order)

    def test_independent_budgets_and_multiple_valid_schedules(self):
        self.assertTrue(grade.evaluate(self.order, self.policy))
        alternate = dict(self.policy, prep=["record", "audit"],
                         branches={"wait": ["release"], "ok": ["confirm"]})
        self.assertTrue(grade.evaluate(dict(reversed(self.order.items())), alternate))
        # Prepared facts are shared, but neither the signal nor a branch's actions leak.
        self.assertEqual((self.order, self.policy), (example(), policy(example())))
        self.order["budget"] -= 1
        self.assertFalse(grade.evaluate(self.order, policy(self.order)))

    def test_handoff_precedes_signal_and_forbidden_facts_are_checked_at_end(self):
        self.order["handoff"] = ["request"]
        later = dict(policy(self.order), prep=[], branches={
            "wait": ["record", "audit", "release"], "ok": ["record", "confirm", "audit"]})
        self.assertTrue(grade.evaluate(self.order, later))
        self.order["handoff"] = ["held"]
        self.assertFalse(grade.evaluate(self.order, dict(later, order=grade.pin(self.order))))
        self.order["cases"][1]["avoid"].append("held")
        self.assertFalse(grade.evaluate(self.order, policy(self.order)))

    def test_one_bad_path_or_branch_shape_rejects_the_entire_result(self):
        for change in (dict(wait=["audit"]), dict(wait=["confirm", "audit"]), dict(wait=None),
                       dict(ok=["audit", "confirm", "confirm"]), dict(ok=[True]), dict(extra=[]),
                       dict(wait=["audit", "unknown"]), dict(ok="confirm audit")):
            branches = dict(self.policy["branches"], **change)
            with self.subTest(change=change):
                self.assertFalse(grade.evaluate(self.order, dict(self.policy, branches=branches)))
        for extra in (None, {}, dict(self.policy, tagged=True), dict(self.policy, branches={"ok": []}),
                      dict(self.policy, contract="policy/2"), dict(self.policy, prep=("record",))):
            self.assertFalse(grade.evaluate(self.order, extra))
        self.assertFalse(grade.evaluate(dict(self.order, request="Another task"), self.policy))

    def test_repetition_cannot_be_hidden_in_prep_even_if_idempotent_and_affordable(self):
        self.order["budget"] = 40
        self.assertTrue(grade.evaluate(self.order, policy(self.order)))
        self.assertFalse(grade.evaluate(self.order, dict(policy(self.order), prep=["record", "audit"])))
        bad = policy(self.order)
        bad["branches"]["ok"].append("audit")
        self.assertFalse(grade.evaluate(self.order, bad))

    def test_empty_paths_and_shared_signals(self):
        self.order["initial"] = ["held"]
        self.order["cases"] = [dict(id=k, signal=["ok"], goal=["ok", "held"], avoid=[])
                               for k in ("a", "b", "c")]
        empty = dict(policy(self.order), prep=[], branches={"a": [], "b": [], "c": []})
        self.assertTrue(grade.evaluate(self.order, empty))

    def test_schema_mistakes_fail_even_when_bound_to_matching_digest(self):
        for key, value in (("budget", True), ("budget", 41), ("request", " "), ("request", "<|"),
                           ("actions", []), ("cases", self.order["cases"] * 2),
                           ("initial", ["prep"]), ("initial", ["request", "request"])):
            bad = dict(self.order, **{key: value})
            self.assertFalse(grade.evaluate(bad, policy(bad)))
        for group, key, value in (("cases", "signal", ["held"]), ("cases", "signal", ["request"]),
                                  ("actions", "id", "audit"), ("actions", "cost", True),
                                  ("actions", "drops", ["open"]), ("actions", "adds", ["request"])):
            bad = deepcopy(self.order)
            bad[group][0][key] = value
            self.assertFalse(grade.evaluate(bad, policy(bad)))

    def test_cli_is_standalone_and_rejects_duplicate_json_keys(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        src, dest = folder/"order.json", folder/"policy.json"
        src.write_text(json.dumps(self.order), encoding="utf-8")
        cli = Path(grade.__file__).resolve()
        raw = json.dumps(self.policy)
        for text, good in ((raw, True), ('{"prep": [],' + raw[1:], False), ("null", False)):
            dest.write_text(text, encoding="utf-8")
            run = subprocess.run([sys.executable, "-I", "-B", cli, src, dest],
                                 cwd=folder, capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0 if good else 1)
            self.assertEqual(json.loads(run.stdout), {"accepted": good})
