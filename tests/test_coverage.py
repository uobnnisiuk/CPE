from pathlib import Path
import tempfile
import unittest

from cpe.line import Recipe, context, run
from cpe.plant import Halt, Plant, read


class Coverage(unittest.TestCase):
    def test_expansion_boundary(self):
        t = dict(title="abc", detail="more")
        self.assertEqual(context(t, None, {"ab"}), "abc more")
        self.assertEqual(context(t, None, {"ab", "bc"}), "abc")
        self.assertEqual(context(t, "weak-signal", {"ab", "bc"}), "abc more")
        self.assertEqual(context(t, None), "abc")
        with self.assertRaises(Halt):
            Recipe(strategy="skip").config()

    def test_switch_invalidates_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Plant(Path(tmp))
            args = Path("examples/pilot.json"), Path("examples/pilot.gold.json")
            run(p, "before", *args)
            result = run(p, "after", *args, Recipe(strategy="coverage"), previous="before")
            self.assertEqual(result["reused"], 0)
            self.assertEqual(read(p.lookup("before") / "delivery.json"),
                             read(p.lookup("after") / "delivery.json"))
