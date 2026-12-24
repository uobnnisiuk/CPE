import unittest

from cpe.studio import compose, maker
from cpe.studio.session import Workspace


class TestCommission(unittest.TestCase):
    def test_zero_inputs(self):
        ws = Workspace()
        def calculate(action,role,msg,count):
            self.assertEqual(msg["start"], "def trial():\n")
            self.assertNotIn("xs",msg["text"])
            return "    return [max(n for n in range(28) if n % 3 == 1)]"
        text = compose.compute("Find it",calculate,compose.explore,ws,assisted=True)
        self.assertIn('"result":[25]',text)
        self.assertEqual(ws.history[0]["operation"],"enumerate")
        self.assertFalse(maker.bind("    return _adapter_input"))
        self.assertEqual(compose.explore(maker.bind("    import os"))["status"],"unavailable")

    def test_route(self):
        order = dict(kind="argument", files={"a.md":"x"},request="question")
        route = maker.commission(order,lambda *a:'{"method":"enumerate"}')
        self.assertEqual(route["route"],"compute")
        self.assertEqual(route["method"],"enumerate")
        self.assertEqual(maker.commission(order,lambda *a:'{"method":"accept"}')["route"],"direct")
        self.assertEqual(maker.advice(order,"short"),"")

    def test_layout(self):
        order = dict(kind="writing", files={"a.md":"a","b.md":"b"},request="write")
        self.assertTrue(maker.advice(order,"X. [a.md]\n"*44))
        self.assertFalse(maker.advice(order,"X. [a.md]\n"*45))
        self.assertTrue(maker.advice(order,"X. [a.md]\n"*91))
        self.assertEqual(maker.commission(order,lambda *a:self.fail())["route"],"outline")
