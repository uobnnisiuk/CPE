import unittest
from unittest.mock import patch
from cpe.plant import Halt, version
from cpe.studio import rehearsal as r
from cpe.studio.session import Workspace


class RehearsalTests(unittest.TestCase):
    def test_window(self):
        order = dict(request="size 17", files={"a.md":"8 and 4"})
        def points(values):
            return r.window(order, dict(status="observed", result=values))
        self.assertEqual(points([1, 2, 5])[:3], [5, 6, 7])
        self.assertIn(17, points([1, 2, 5]))
        for values in ([False, 1], [1, 1], [2, 1], [1, 121], [], "prediction"):
            self.assertFalse(points(values))

    def test_measure(self):
        f = "def trial(xs):\n    return xs[0]**2"
        self.assertEqual(r.vary(f,[1,4])["pairs"], [[1,1],[4,16]])
        for suffix in ["return 7", "xs.append(0)", "import os", "return 1//xs[0]"]:
            self.assertEqual(r.vary("def trial(xs):\n    "+suffix,[1,0])["status"],"unavailable")
        with self.assertRaises(Halt):
            r.vary(f,[1,1])
        with patch.object(r.differential,"_observe",
                          side_effect=[([dict(value=1)],None),([dict(value=True)],None)]):
            self.assertEqual(r.vary(f,[1])["status"],"unavailable")

    def test_provenance(self):
        ws = Workspace()
        ws.record("enumerate",ws.remember("p","experiment"),
                  dict(result="conclusion",source=version("experiment"),status="observed"))
        self.assertIsNone(r.evidence(ws))
        ws.shelf["p1"] = "replacement"
        with self.assertRaises(Halt):
            r.evidence(ws)
