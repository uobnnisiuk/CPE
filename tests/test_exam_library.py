"""Synthetic offline checks for a three-function library."""
import unittest
from unittest.mock import patch

from exam_studio import evaluate


def example(xs, expected):
    return dict(args=[xs], expected=expected)


class LibraryExam(unittest.TestCase):
    good = ("def size(xs): return len(xs)\n"
            "def total(xs): return sum(xs)\n"
            "def flags(xs): return [bool(x) for x in xs]\n")

    def setUp(self):
        self.order = dict(kind="library", request="Write three functions.",
                          files={"notes.md": "Use integer inputs."}, api=[
            dict(name="size", purpose="Count.", tests=[example([], 0)]),
            dict(name="total", purpose="Sum.", tests=[example([], 0)]),
            dict(name="flags", purpose="Flag nonzero.", tests=[example([], [])]),
        ])
        inputs = [[0], [1], [1, 1], [-1, 1], [2331, -5, 0]]
        self.tests = dict(size=[example(xs, len(xs)) for xs in inputs],
                          total=[example(xs, sum(xs)) for xs in inputs],
                          flags=[example(xs, list(map(bool, xs))) for xs in inputs])

    def test_combined_evidence(self):
        self.assertEqual(evaluate(self.order, self.good, self.tests),
                         dict(verdict="Pass", checked=18, errors=[]))
        # A private-only solution must still pass the public examples.
        wrong = self.good.replace("len(xs)", "len(xs) or -1")
        self.assertEqual(evaluate(self.order, wrong, self.tests),
                         dict(verdict="Fail", checked=1, errors=["program"]))

    def test_hidden_failure_and_type_mismatch_disclose_no_cases(self):
        for expr, replacement, checked in (("sum(xs)", "sum(xs) if len(xs)<3 else 0", 12),
                                            ("bool(x)", "int(bool(x))", 14)):
            outcome = evaluate(self.order, self.good.replace(expr, replacement), self.tests)
            self.assertEqual(outcome, dict(verdict="Fail", checked=checked, errors=["program"]))

    def test_all_cases_beyond_the_minimum_are_run(self):
        self.tests["flags"].append(example([101], [True]))
        wrong = self.good.replace("bool(x)", "bool(x) and x != 101")
        self.assertEqual(evaluate(self.order, wrong, self.tests),
                         dict(verdict="Fail", checked=19, errors=["program"]))

    def test_only_declared_independent_definitions(self):
        for source in (self.good + "def part_1(xs): return xs\n",
                       self.good.replace("len(xs)", "total([1 for x in xs])"),
                       self.good.replace("size(xs)", "size(xs, y=0)"),
                       self.good.replace("sum(xs)", "sum(xs) + (xs.clear() or 0)"),
                       "import os\n" + self.good):
            with self.subTest(source=source):
                self.assertEqual(evaluate(self.order, source, self.tests)["verdict"], "Fail")

    @patch("exam_studio.inspect")
    def test_each_api_requires_five_distinct_unseen_inputs(self, worker):
        cases = self.tests["size"]
        for invalid in (None, [], dict(self.tests, other=[]), {"size": cases},
                        dict(size=cases, total=cases, other=cases),
                        dict(self.tests, size=cases[:4]),
                        dict(self.tests, size=cases[:4] + cases[:2]),
                        dict(self.tests, size=cases[:4] + [example([], 0)]),
                        dict(self.tests, size=cases + [example([], False)]),
                        dict(self.tests, size=cases + [example(1, 1)]),
                        dict(self.tests, size=cases + [example([3], (1,))]),
                        dict(self.tests, size=cases + [dict(args=[[]])])):
            self.assertEqual(evaluate(self.order, self.good, invalid)["verdict"], "Inconclusive")
        worker.assert_not_called()

    @patch("exam_studio.inspect")
    def test_order_alone_sets_the_interface(self, worker):
        first, *rest = self.order["api"]
        for api in (rest, [first, first, *rest], [rest[0], *rest],
                    [dict(first, uses=["total"]), *rest], [dict(first, tests=[]), *rest]):
            order = dict(self.order, api=api)
            self.assertEqual(evaluate(order, self.good, self.tests)["verdict"], "Inconclusive")
        worker.assert_not_called()

    def test_worker_must_confirm_exact_count(self):
        for answer in (dict(verdict="Pass", checked=17, errors=[]),
                       dict(verdict="Pass", checked=18, errors=["details"]),
                       dict(verdict="Pass", checked=18.0, errors=[]), None, OSError()):
            with patch("exam_studio.inspect", return_value=answer,
                       side_effect=answer if isinstance(answer, Exception) else None):
                self.assertEqual(evaluate(self.order, self.good, self.tests),
                                 dict(verdict="Inconclusive", checked=0, errors=["worker"]))
