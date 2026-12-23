"""Public-only checks of the composition law and two archived products."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import unittest
from zipfile import ZipFile

from cpe.generative import equipment, planning, relations
from cpe.plant import Halt, decode, read

ROOT = Path(__file__).resolve().parents[1]
HARBOR = ROOT/"examples/e9/final/harbor.json"
POLICY = dict(arg="rain", ops=[dict(op="repeat", separator=0,
                                    fields=dict(days="sum", spells="sum", longest="max"))])


class PublicRelations(unittest.TestCase):
    def setUp(self):
        self.order = decode(read(HARBOR))

    def test_archived_shipments_under_isolation(self):
        original = planning.external_functions(self.order)
        extended = planning.external_functions(relations.expand(self.order, POLICY))
        self.assertEqual(len(extended[0]["tests"]), 8)
        # Negative control for this particular order. Padding or reversing
        # preserves all three counts, including the old incorrect formula.
        invariant = deepcopy(original)
        for case in original[0]["tests"]:
            rain, = case["args"]
            for variant in ([0]+rain, rain+[0], rain[::-1]):
                invariant[0]["tests"].append(dict(args=[variant], expected=case["expected"]))
        with ZipFile(ROOT/"records/e9/traces.zip") as outer:
            for arm in ("standard", "candidate"):
                with ZipFile(BytesIO(outer.read(arm+"/runs/harbor/delivery.zip"))) as package:
                    code = package.read("solution.py").decode()
                self.assertTrue(equipment.passes(equipment.public_api(code, original), original))
                self.assertTrue(equipment.passes(equipment.public_api(code, invariant), invariant))
                report = equipment.public_api(code, extended)
                expected = ("Fail", 5) if arm == "standard" else ("Pass", 8)
                self.assertEqual((report["verdict"], report["checked"]), expected)

    def test_nonleading_argument_and_no_aliasing(self):
        api = self.order["interface"]
        api["args"].insert(0, "customer")
        for case in api["tests"]:
            case["args"].insert(0, 123)
        copy = deepcopy(self.order)
        expanded = relations.expand(self.order, POLICY)
        self.assertEqual(expanded, relations.expand(copy, POLICY))
        tests = expanded["interface"]["tests"]
        self.assertEqual(tests[:4], api["tests"])
        data = api["tests"][0]["args"][1]
        self.assertEqual(tests[4], dict(args=[123, data+[0]+data],
                                        expected=dict(days=8, spells=6, longest=2)))
        tests[4]["args"][1].clear()
        tests[0]["expected"].clear()
        self.assertEqual(self.order, copy)

    def test_public_duplicates_retained_and_derived_once(self):
        cases = self.order["interface"]["tests"]
        cases.append(deepcopy(cases[0]))
        extended = relations.expand(self.order, POLICY)["interface"]["tests"]
        self.assertEqual(extended[:5], cases)
        self.assertEqual(len(extended), 9)
        cases[-1]["expected"]["days"] += 1
        with self.assertRaisesRegex(Halt, "contradictory"):
            relations.expand(self.order, POLICY)

    def test_contradiction_with_original_blocks(self):
        self.order["interface"]["tests"].append(
            dict(args=[[0]], expected=dict(days=1, spells=1, longest=1)))
        with self.assertRaisesRegex(Halt, "contradictory"):
            relations.expand(self.order, POLICY)

    def test_fail_closed_on_wrong_policy_or_scope(self):
        op = POLICY["ops"][0]
        for policy in (None, {}, dict(POLICY, arg="unknown"), dict(POLICY, extra=True),
                       dict(POLICY, ops=[]), dict(POLICY, ops=[op, op]),
                       dict(POLICY, ops=[dict(op, op="infer")]),
                       dict(POLICY, ops=[dict(op, fields={"days": "sum"})]),
                       dict(POLICY, ops=[dict(op, fields=dict(op["fields"], days="guess"))]),
                       dict(POLICY, ops=[dict(op, separator=float("nan"))])):
            with self.subTest(policy=policy), self.assertRaises(Halt):
                relations.expand(self.order, policy)
        with self.assertRaises(Halt):
            relations.expand(dict(self.order, policy=POLICY), POLICY)
        case = self.order["interface"]["tests"][0]
        case["args"][0] = "not a list"
        with self.assertRaises(Halt):
            relations.expand(self.order, POLICY)
        case["args"][0] = [1]
        case["expected"]["days"] = True
        with self.assertRaises(Halt):
            relations.expand(self.order, POLICY)

    def test_never_truncate_or_drop_public_examples_to_fit(self):
        api = self.order["interface"]
        api["tests"] = [dict(args=[[i]], expected=dict(days=1, spells=1, longest=1))
                        for i in range(1, 12)]
        planning.intake(self.order, self.order["request"])
        with self.assertRaises(Halt):
            relations.expand(self.order, POLICY)
        self.assertEqual(len(api["tests"]), 11)
        api["tests"] = [dict(args=[[1]*800], expected=dict(days=800, spells=1, longest=800))]
        planning.intake(self.order, self.order["request"])
        with self.assertRaises(Halt):
            relations.expand(self.order, POLICY)
