"""Synthetic linkage contracts. All candidate code goes through the isolated worker."""
import unittest

import exam_studio
from cpe.plant import Halt
from cpe.studio import inspection, instruments, runtime


def fixture(count=2, *, linked=True):
    names = ("alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf")
    order = dict(kind="library", request="Implement the length offsets.",
                 files={"brief.md": "Inputs are lists of integers."}, api=[])
    if linked:
        order["linkage"] = "dag/1"
    held = {}
    for i, name in enumerate(names[:count]):
        order["api"].append(dict(name=name, purpose=f"Return length plus {i}.",
                                 tests=[dict(args=[[7]], expected=1+i)]))
        held[name] = [dict(args=[list(range(n))], expected=n+i) for n in (0, 2, 3, 4, 5)]
    return order, held


class LinkedTests(unittest.TestCase):
    def check_product(self, pair, code, verdict="Pass"):
        order, held = pair
        self.assertEqual(instruments.validate(order), order)
        for gate, args, n in ((instruments.incident, (), 1), (inspection.inspect, (), 1),
                              (exam_studio.evaluate, (held,), 6)):
            with self.subTest(gate=gate.__name__):
                report = gate(order, code, *args)
                self.assertEqual(report["verdict"], verdict, report)
                if verdict == "Pass":
                    self.assertEqual(report["checked"], n * len(order["api"]))
                    self.assertEqual(report["errors"], [])

    def test_contract_is_explicit_and_bounded(self):
        self.assertEqual(runtime.allocation("whole"), runtime.allocation("fork"))
        valid, _ = fixture(3)
        for order in [fixture(0)[0], fixture(7)[0], fixture(2, linked=False)[0],
                      dict(valid, mode="fork"), dict(valid, linkage="dag/2"),
                      dict(valid, linkage=None), dict(valid, linkage=True)]:
            with self.subTest(order=order), self.assertRaises(Halt):
                instruments.validate(order)
        for changes in (dict(name="part_1"), dict(name="bravo"), dict(name="sum"),
                        dict(uses=["bravo"]), dict(tests=[])):
            order, _ = fixture()
            order["api"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(Halt):
                instruments.validate(order)

    def test_public_edges_require_opt_in(self):
        plain = ("def alpha(xs): return len(xs)\n"
                 "def bravo(xs): return len(xs)+1\n"
                 "def charlie(xs): return len(xs)+2\n")
        linked = plain.replace("len(xs)+1", "alpha(xs)+1")
        legacy = fixture(3, linked=False)
        self.check_product(legacy, plain)
        self.check_product(legacy, linked, "Fail")
        self.check_product(fixture(3), linked)

    def test_single_api_and_optional_helpers(self):
        self.check_product(fixture(1), "def alpha(xs): return len(xs)\n")
        self.check_product(fixture(1), "def alpha(xs): return part_3(xs)\n"
                                      "def part_3(xs): return len(xs)\n")

    def test_shared_and_transitive_dependencies_in_arbitrary_definition_order(self):
        self.check_product(fixture(6), """
def foxtrot(xs): return echo(xs)+1
def alpha(xs): return part_1(xs)
def bravo(xs): return alpha(xs)+1
def echo(xs): return delta(xs)+1
def part_1(xs): return part_2(xs)
def charlie(xs): return bravo(xs)+alpha(xs)-part_2(xs)+1
def part_3(xs): return len(xs)
def part_2(xs): return part_3(xs)
def delta(xs): return charlie(xs)+1
""")

    def test_reject_unreachable_cycles_and_unlinked_helpers(self):
        # Every sampled input would give the right value if only execution were checked.
        direct = "def alpha(xs): return len(xs)\n"
        other = "def bravo(xs): return alpha(xs)+1\n"
        for code in (
            "def alpha(xs): return alpha(xs) if len(xs)>8 else len(xs)\n",
            "def alpha(xs): return bravo(xs)-1 if len(xs)>8 else len(xs)\n",
            "def alpha(xs): return part_1(xs)\n"
            "def part_1(xs): return bravo(xs)-1 if len(xs)>8 else len(xs)\n",
            direct+"def part_1(xs): return len(xs)\n",
            "def alpha(xs): return part_4(xs)\ndef part_4(xs): return len(xs)\n",
            "def alpha(xs): return part_1(xs)\ndef part_1(ys): return len(ys)\n",
            direct+direct,
        ):
            with self.subTest(code=code):
                self.check_product(fixture(), code+other, "Fail")

    def test_reject_indirect_and_hidden_references_even_if_also_called_directly(self):
        for body in (
            "alias = alpha\n    return alias(xs)+1",
            "alias = alpha\n    return alpha(xs)+1",
            "return alpha(xs)+list(map(alpha,[xs]))[0]-len(xs)+1",
            "alpha = len\n    return alpha(xs)+1",
            "return absent(xs) if len(xs)>8 else len(xs)+1",
        ):
            with self.subTest(body=body):
                self.check_product(fixture(), "def alpha(xs): return len(xs)\n"
                                   "def bravo(xs):\n    "+body+"\n", "Fail")

    def test_internal_code_obeys_worker_and_output_contract(self):
        for body in ("n = len(xs)\n    xs.append(9)\n    return n",
                     "import math\n    return len(xs)",
                     "return open('unused') if False else len(xs)",
                     "return True"):
            with self.subTest(body=body):
                self.check_product(fixture(1), "def alpha(xs): return part_1(xs)\n"
                                   "def part_1(xs):\n    "+body+"\n", "Fail")

    def test_offline_acceptance_checks_each_interface_without_exposing_its_cases(self):
        order, held = fixture()
        code = ("def alpha(xs): return len(xs)\n"
                "def bravo(xs): return alpha(xs)+1 if len(xs)<5 else 987654\n")
        self.assertEqual(instruments.incident(order, code)["verdict"], "Pass")
        self.assertEqual(inspection.inspect(order, code)["verdict"], "Pass")
        report = exam_studio.evaluate(order, code, held)
        self.assertEqual(report, dict(verdict="Fail", checked=12, errors=["program"]))
        for cases in ({"alpha": held["alpha"]}, dict(held, bravo=held["bravo"][:4]),
                      dict(held, bravo=held["bravo"][:4]+order["api"][1]["tests"])):
            with self.subTest(cases=cases):
                self.assertEqual(exam_studio.evaluate(order, code, cases)["verdict"],
                                 "Inconclusive")
