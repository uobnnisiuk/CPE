import json
import unittest
from unittest.mock import patch
from cpe.studio import compose
from cpe.studio.session import Workspace


class ComposeTest(unittest.TestCase):
    def test_computation(self):
        report = compose.explore("def trial(xs):\n    return [n for n in range(8) if n%4==1]")
        self.assertEqual(report["result"], [1, 5])
        self.assertNotIn("verdict", report)
        for line in ["import os", "return open('test')", "xs.append(1)", "return (1, 2)",
                     "return [0]*300", "return 0/0"]:
            self.assertEqual(compose.explore("def trial(xs):\n    "+line)["status"], "unavailable")

    def test_observation(self):
        with patch.object(compose.differential, "_observe",
                          side_effect=[([{"value":1}], None), ([{"value":True}], None)]):
            self.assertEqual(compose.explore("program")["status"], "unavailable")
        ws = Workspace()
        replies = iter(["    import math", "    return sum(range(5))"])
        out = compose.compute("example", lambda *args:next(replies), compose.explore, ws)
        self.assertIn('"result":10', out)
        self.assertEqual([row["observation"]["status"] for row in ws.history], ["unavailable","observed"])
        self.assertEqual(len(ws.shelf), 2)

    def test_sources(self):
        order = dict(files={"x.md":"A","z.md":"B"})
        def bind(s, names):
            return compose.render(order, json.dumps(dict(lines=[dict(sentence=s,sources=names)])))
        self.assertEqual(bind("Good.", ["x.md","z.md"]), "Good. [x.md] [z.md]\n")
        for s,names in [("N.","x.md"),("N.",[]),("N.",["madeup.md"]),
                        ("N. [z.md]",["x.md"]),("N.\nNew.",["x.md"])]:
            self.assertIsNone(bind(s,names))
        self.assertIsNone(compose.render(order,'{"lines":[],"accept":true}'))

    def test_invalid_route(self):
        order = dict(request="Write", kind="writing", files={"a.md":"Q","b.md":"V"})
        choice = compose.strategy(order, lambda *args:'{"route":"compute","plan":"x"}')
        self.assertEqual(choice["route"],"direct")
