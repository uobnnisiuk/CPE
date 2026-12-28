"""Synthetic rejected sources only. The trim operation never runs a body."""
import unittest
from unittest.mock import patch

from cpe.studio import instruments, interventions


class TrimUnused(unittest.TestCase):
    order = dict(kind="library", linkage="dag/1", api=[
        dict(name=name, tests=[dict(args=[[1]], expected=1)])
        for name in ("alpha", "bravo")])
    rejection = dict(verdict="Fail", checked=0, errors=["ValueError unused helper"])
    plain = "def alpha(xs): return len(xs)\ndef bravo(xs): return alpha(xs)\n"

    def trim(self, source):
        screen = instruments.incident(self.order, source)
        self.assertEqual(screen, self.rejection)
        with patch("cpe.studio.linked_worker.inspect", side_effect=AssertionError):
            return interventions.trim_unused(self.order, source, screen)

    def test_shared_transitive_calls_and_unexercised_branch(self):
        kept = [
            "def part_2(xs): return len(xs)\n",
            "def bravo(xs): return part_2(xs)\n",
            "def part_1(xs):\n    # 比較\u2028を保持\n    return part_2(xs) + 1\n",
            "def alpha(xs):\n    return part_1(xs) if len(xs)>8 else bravo(xs)\n",
        ]
        orphan = "def part_3(xs): return alpha(xs)\n"
        source = kept[0] + orphan + "".join(kept[1:])
        self.assertEqual(self.trim(source), "".join(kept))

    def test_unreachable_chain_and_textual_reference(self):
        plain = self.plain.replace("len(xs)", "len(xs)  # part_1(xs)")
        source = plain + ("def part_1(xs): return part_2(xs)\n"
                          "def part_2(xs): return part_3(xs)\n"
                          "def part_3(xs): return 1 // 0\n")
        self.assertEqual(self.trim(source), plain)

    def test_preserve_physical_lines(self):
        body = "def alpha(xs):\r\n    # 残す\r\n    return len(xs)\r\n"
        source = body + "def part_1(xs): return 0\r\ndef bravo(xs): return alpha(xs)\r\n"
        self.assertEqual(self.trim(source), body + "def bravo(xs): return alpha(xs)\r\n")

    def test_transfer_keeps_donor_dependencies_and_drops_displaced_helper(self):
        def draft(edges):
            return dict(units={name:name for name in edges},
                        trace=dict(calls={k:dict(uses=v) for k,v in edges.items()}))
        before = draft(dict(alpha=["part_1"], bravo=[], part_1=[]))
        after = draft(dict(alpha=["part_2"], bravo=[], part_2=["part_3"], part_3=[]))
        revised = interventions.transfer(self.order, before, after, ["alpha","part_2","part_3"])
        self.assertEqual(revised, "alpha\nbravo\npart_2\npart_3")

    def test_other_isolated_failures_never_parsed_locally(self):
        for extra in ("def part_1(xs): return part_4(xs)\n", "def alpha(xs): return 2\n",
                      "def part_1(xs): import os\n", "def part_1(xs): return (\n"):
            source = self.plain + extra
            screen = instruments.incident(self.order, source)
            self.assertEqual(screen["verdict"], "Fail")
            with self.subTest(extra=extra), patch("ast.parse", side_effect=AssertionError):
                self.assertIsNone(interventions.trim_unused(self.order, source, screen))

    def test_strict_gate(self):
        with patch("ast.parse", side_effect=AssertionError):
            for report in (dict(verdict="Pass", checked=2, errors=[]),
                           dict(self.rejection, checked=1),
                           dict(self.rejection, verdict="Inconclusive"),
                           dict(self.rejection, errors=self.rejection["errors"]+["another"])):
                self.assertIsNone(interventions.trim_unused(self.order, self.plain, report))
            for order in (dict(self.order, kind="design"), dict(self.order, linkage=None)):
                self.assertIsNone(interventions.trim_unused(order, self.plain, self.rejection))
            self.assertIsNone(interventions.trim_unused(self.order, "x"*16002, self.rejection))
