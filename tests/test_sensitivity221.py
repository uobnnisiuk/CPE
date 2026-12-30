import unittest
from unittest.mock import patch

from cpe.plant import Halt
import study_sensitivity221 as study


class Sensitivity(unittest.TestCase):
    def test_public_exclusion_and_bounds(self):
        public = study.public_words()
        groups, swaps = study.suites(public)
        self.assertEqual(set(swaps.values()), set(public))
        self.assertEqual({k: len(v) for k, v in groups.items()},
                         dict(through_two=57, length_three=343, boundaries=4, fresh_swaps=11))
        words = set().union(*groups.values())
        self.assertTrue(words.isdisjoint(public))
        self.assertEqual(len(words), 415)
        self.assertEqual(max(map(len, words)), study.BOUND)
        self.assertEqual(study.reports(groups["boundaries"][0])[0][study.API], [1, 1, 1, 0])

    def test_symmetry_can_hold_for_wrong_reference(self):
        public = study.public_words()
        _, swaps = study.suites(public)
        checks = [dict(match=False, outcome=dict(ok=True, value=[])) for _ in public]
        predictions = {xs: dict(value=[]) for xs in swaps}
        predictions[next(iter(swaps))] = dict(error="raised ValueError")
        counts = study.symmetry(dict(checks=checks), public, swaps, predictions)
        self.assertEqual(counts, dict(unavailable=1, changed=0, invariant_wrong=10,
                                      invariant_correct=0))

    def test_repeated_real_products_and_generated_function(self):
        words = [(), (1,), (2, -2), (3, -3)]
        info, actual = study.products(words)
        self.assertEqual([v["workers"] for v in info.values()], [2, 2])
        workers, predictions = study.predict("def booked_counts(xs):\n    return [1] * len(xs)", words)
        self.assertEqual(workers, 2)
        truth = {xs: study.reports(xs)[0][study.API] for xs in words}
        counts = study.score(words, truth, actual, predictions, {})
        self.assertEqual(counts["b3_miss"], 2)
        self.assertEqual(counts["b2_false_alarm"], 2)
        self.assertEqual(counts["wrong_reference"], 2)
        self.assertEqual(counts["unavailable"], 0)

    def test_invalid_correction_and_missing_probe(self):
        words = [(2, -2), (1,), (), (3, -3)]
        expected = dict(zip(words, [[1, 0], [1], [], [1, 0]], strict=True))
        actual = dict(b2=expected, b3={(2, -2): [1, 1], (1,): [1], (): [], (3, -3): [1, 1]})
        guesses = {(2, -2): dict(value=[1, 2]), (1,): dict(value=[True]),
                   (): dict(error="raised ValueError"), (3, -3): dict(value=[1, 0])}
        first = {}
        counts = study.score(words, expected, actual, guesses, first)
        self.assertEqual(counts["b3_detection"], 1)
        self.assertEqual(counts["b3_both_wrong_different"], 1)
        self.assertEqual(counts["b3_false_alarm"], 1)
        self.assertEqual(counts["unavailable"], 1)
        self.assertEqual(first["wrong_reference"]["xs"], (1,))

    def test_unstable_probe_invalidates_entire_batch(self):
        a = [dict(value=[]), dict(value=[1])], None
        b = [dict(value=[]), dict(value=[True])], None
        with patch.object(study.differential, "_observe", side_effect=[a, b]):
            workers, rows = study.predict("unused", [(), (1,)])
        self.assertEqual(workers, 2)
        self.assertEqual([r["error"] for r in rows.values()], ["inconsistent observations"] * 2)

    def test_calibration_counts_execution_failures_separately(self):
        expected = {xs: study.reports(xs)[0][study.API] for xs in study.public_words()}
        checks = [dict(match=True, outcome=dict(executions=2, ok=True, value=v))
                  for v in expected.values()]
        session = dict(checks=checks)
        self.assertTrue(study.calibration(session, expected)["retained"])
        checks[0] = dict(match=False, outcome=dict(executions=2, ok=False, error="invalid"))
        checks[1] = dict(match=False, outcome=dict(executions=2, ok=True, value=[]))
        self.assertEqual(study.calibration(session, expected),
                         dict(matches=2, failures=1, workers=8, retained=False))
        checks[0]["match"] = True
        with self.assertRaises(Halt):
            study.calibration(session, expected)
