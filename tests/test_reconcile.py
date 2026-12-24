import unittest

from cpe.plant import Halt
from cpe.studio import experience
from cpe.studio.reconcile import obligations, reconcile, select


class IndependentView(unittest.TestCase):
    def test_scope(self):
        order = dict(kind="argument", files={"note.md":"material"}, request="public")
        card = experience.recall(False)
        message = obligations(order, card)
        self.assertIn("material", message["text"])
        self.assertNotIn("previous-candidate", message["text"])
        result = reconcile(order, "previous-candidate", {}, "proposed method")
        self.assertIn("previous-candidate", result["text"])
        self.assertIn("proposed method", result["text"])
        with self.assertRaises(Halt):
            reconcile(order, "candidate", {}, "<|invalid|>")

    def test_select_only_against_known_defect(self):
        good, bad, unsure = [dict(verdict=v) for v in ("Pass", "Fail", "Inconclusive")]
        self.assertEqual(select("a", good, "b", bad), ("a", good, "restore"))
        self.assertEqual(select("a", bad, "b", bad), ("b", bad, "replace"))
        self.assertEqual(select("a", good, "b", unsure), ("b", unsure, "replace"))
        self.assertEqual(select("a", bad, "b", good), ("b", good, "replace"))
        self.assertEqual(select("a", good, "a", good), ("a", good, "retain"))
