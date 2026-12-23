import unittest

from cpe.methods import assign, observe, propose
from cpe.plant import Halt

KEYS = ("ratio", "gap")


def fit(rows):
    return propose("one", KEYS, observe(rows, KEYS), ["f"*64])


def apply(policy):
    return assign(policy, "one", KEYS, [dict(ratio=n, gap=20) for n in (44, 45, 50)], "a", "b")


class MethodTests(unittest.TestCase):
    def setUp(self):
        self.rows = [(i, 0, dict(ratio=n, gap=20), i > 0, True)
                     for i, n in enumerate((43, 46, 49, 58))]

    def test_specific_support_and_retraction(self):
        policy = fit(self.rows)
        self.assertEqual(apply(policy), ["b", "a", "a"])
        # A new adverse observation can retire a rule without changing old evidence.
        self.assertEqual(apply(fit(self.rows+[(5, 0, dict(ratio=70, gap=22), False, True)])), ["b"]*3)
        self.assertEqual(apply(policy), ["b", "a", "a"])

    def test_never_count_repeated_observations_as_independent(self):
        with self.assertRaises(Halt):
            fit(self.rows+self.rows[:1])
        self.assertIsNone(fit([(0, i, s, a, b) for i, _, s, a, b in self.rows])["support"])

    def test_no_implicit_transfer_or_privilege(self):
        original = fit(self.rows)
        for change in [dict(scope="other"), dict(contract=True), dict(sources=[]),
                       dict(sources=["f"*64]*2), dict(sources={"a"*64: "fake"}), dict(evidence="g"*64),
                       dict(support=dict(original["support"], hits=1)), dict(command="infer")]:
            with self.assertRaises(Halt):
                apply(original | change)
