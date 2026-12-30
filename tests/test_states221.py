from itertools import product
from pathlib import Path
import unittest
from unittest.mock import patch

from cpe.plant import Halt, decode, read
import study_states221 as study


class Kiosk(unittest.TestCase):
    def test_public_clock_and_bound(self):
        self.assertEqual(len(study.public_words()), 4)
        self.assertEqual(study.reports(())[0], dict(booked_counts=[], full_starts=[]))
        self.assertEqual(study.reports([1, 1] + [0] * 18)[0]["booked_counts"], [1] * 6 + [0] * 14)
        for xs in ([0] * 21, [4], [-4], [True]):
            with self.assertRaises(Halt):
                study.reports(xs)

    def test_previous_full_bit_survives_expiry(self):
        # After minute 3 the same remaining times (0,1,2) require different
        # entry bits on the same next action.
        self.assertEqual(study.reports([1, 2, 3, 1])[0]["full_starts"], [3])
        self.assertEqual(study.reports([0, 2, 3, 1])[0]["full_starts"], [4])

    def test_reference_lift_and_concrete_paths(self):
        graph, covers = study.models((study.FREE,))
        self.assertEqual(graph["labelled"], dict(states=148, edges=1036, max_distance=8))
        self.assertEqual(graph["all_labels"], dict(states=38, edges=210, max_distance=8))
        self.assertFalse(any(graph["noncommuting_edges"].values()))
        # Replay concrete access words and check that their last edges really
        # span the same labelled graph after consistent renaming.
        concrete = set()
        for name, group in study.GROUPS.items():
            lifted = set()
            for xs in covers[name]:
                state = (study.FREE,)
                for a in xs[:-1]:
                    state, _ = study.step(state, a)
                lifted.update((study.permute(state, p), study.rename(xs[-1], p)) for p in group)
            if name == "labelled":
                concrete = lifted
                self.assertEqual(len(concrete), 1036)
            self.assertEqual(lifted, concrete)

    def test_product_rejects_invalid_group_and_keeps_witnesses(self):
        graph, _ = study.models((study.FREE, study.FREE))
        self.assertEqual(graph["all_labels"], dict(rejected=True))
        self.assertEqual({p for p, n in graph["noncommuting_edges"].items() if not n}, {"123", "132"})
        expected = dict(booked_counts=(2, -2), full_starts=(1, 1, 2, -2, 3))
        for name in ("labelled", "fix_one"):
            self.assertEqual(graph[name]["shortest"], expected)
            self.assertEqual(graph[name]["max_distance"], 14)
        _, covers = study.models((study.FREE,))
        merged = study.merged_prefixes(expected["full_starts"], covers["labelled"])
        self.assertEqual(merged["cover_word"], (1, 3))
        self.assertEqual(merged["before_last_reference"], ((2, 0, 0), False))
        self.assertEqual(merged["before_last_fault"]["witness"], ((2, 1, 0), False))
        self.assertNotIn(expected["full_starts"], covers["labelled"])

    def test_real_after_combined_short_logs(self):
        trials = decode(read(Path("records/e220/clock.json")))["trials"]
        words = [xs for n in range(3) for xs in product(study.ACTIONS, repeat=n)]
        canonical = set(study.representatives(words, study.S3))
        partial = set(study.representatives(words, study.FIX_ONE))
        self.assertEqual((len(words), len(canonical), len(partial)), (57, 17, 35))
        for component, key in enumerate(("b2", "b3")):
            source = trials[key]["changes"]["after"]["combined"]["text"]
            witness = (1, 1, 2, -2, 3)
            stats, observed = study.measure(source, words + [witness], component)
            self.assertEqual(stats["workers"], 8)
            self.assertEqual(stats["probes_differing_from_hypothesis"], 0)
            failed = {xs for xs in words if observed[xs] != study.reports(xs)[0]}
            self.assertEqual(failed, {(2, -2), (3, -3)} if component else set())
            self.assertFalse(canonical & failed)
            self.assertEqual(partial & failed, {(2, -2)} if component else set())
            self.assertEqual(observed[witness]["full_starts"], [5] if component else [])

    def test_worker_failure_or_bool_cannot_count_as_agreement(self):
        for response in (None, [], [dict(booked_counts=[True], full_starts=[])]):
            with patch.object(study.linked_worker, "sample", return_value=response):
                with self.assertRaises(Halt):
                    study.measure("unused", [(1,)], 0)
