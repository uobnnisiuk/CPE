import unittest

from cpe.studio.rational import probe


class RationalProbeTests(unittest.TestCase):
    def test_exact_values(self):
        self.assertEqual(
            probe(" (1 / 3 + 2/5) * -2 ", "-22/15"),
            {"status": "ok", "equal": True, "left": "-22/15", "right": "-22/15"},
        )
        self.assertEqual(
            probe("9007199254740993 - 9007199254740992", "0"),
            {"status": "ok", "equal": False, "left": "1", "right": "0"},
        )

    def test_precedence_and_associativity(self):
        for source, expected in (
            ("-2**2", "-4"), ("(-2)**(8/2)", "16"), ("2**1**2", "2"),
            ("2**0", "1"), ("8/4/2", "1"), ("1--2 * +3", "7"),
        ):
            with self.subTest(source=source):
                self.assertTrue(probe(source, expected)["equal"])

    def test_unavailable_does_not_echo_either_input(self):
        for bad in (
            None, 1, "", "1 2", "1+", "()", "(1", "1)", "2(3)", "2//3",
            "x", "1.5", "1e3", "１", "1_0", "1%2", "1^2", "abs(1)",
            "1/(2-2)", "0**0", "2**-1", "2**5", "2**(1/2)",
            "1" * 19, " " * 128 + "1", "(" * 17 + "1" + ")" * 17,
            "-" * 17 + "1", "((2**4)**4)**4**4",
            "(((999999999999999999**4)**4)**4)**4", "(((1/99999999)**4)**4)**4",
        ):
            with self.subTest(bad=bad):
                self.assertEqual(probe(bad, "17"), {"status": "unavailable"})
                self.assertEqual(probe("17", bad), {"status": "unavailable"})

    def test_limits_inclusive(self):
        source = "(" * 16 + "9" * 18 + ")" * 16
        self.assertTrue(probe(source.ljust(128), "9" * 18)["equal"])
