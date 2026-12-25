import unittest

from cpe.studio import footholds, library, prototypes, runtime


class StageTests(unittest.TestCase):
    entry = dict(name="score",tests=[dict(args=[[2,1]],expected=5),dict(args=[[1]],expected=2)])

    def observe(self,program):
        report = prototypes.experiment(footholds.contract(self.entry),program)
        return footholds.obstacle(self.entry,program,report)

    def test_staged_residual(self):
        first = "def stage(xs):\n    val = sum(xs)\n    return [val,len(xs)]"
        self.assertFalse(self.observe(first))
        code,reason = footholds.combine(self.entry,first,"def finish(partial):\n    return sum(partial)")
        self.assertFalse(reason)
        self.assertEqual(library.diagnose([self.entry],code)["verdict"],"Pass")
        leak,_ = footholds.combine(self.entry,first,"def finish(partial):\n    return val+partial[1]")
        self.assertEqual(library.diagnose([self.entry],leak)["verdict"],"Fail")
        masked = "def finish(partial):\n    sum = partial[0]\n    return sum"
        self.assertIsNone(footholds.combine(self.entry,first,masked)[0])
        for raw in ("return xs","return 0","partial=[]\n    return partial",
                    "return list(map(lambda partial: partial,partial))"):
            self.assertIsNone(footholds.combine(self.entry,first,"def finish(partial):\n    "+raw)[0])

    def test_observation_is_not_approval(self):
        for expr in ("xs","0","xs.pop()","open('a')"):
            self.assertTrue(self.observe("def stage(xs):\n    return "+expr))
        self.assertFalse(self.observe("def stage(xs):\n    return len(xs)"))

    def test_equal_ceiling(self):
        self.assertEqual(runtime.allocation("roomier"),runtime.allocation("foothold"))
        self.assertEqual(runtime.allocation("relink")["tools"],16)
