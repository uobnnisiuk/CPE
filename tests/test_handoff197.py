import unittest

from cross_handoff197 import effect, prompt
from test_export197 import CASES


class Handoff(unittest.TestCase):
    def test_separate(self):
        for key in ("query","units"):
            text = prompt(key)["text"]
            self.assertNotIn("--units",text)
            self.assertNotIn("25.4",text)
            self.assertNotIn("default:",text)
        text = prompt("units",[CASES["options"]["format"]])["text"]
        self.assertNotIn("--units",text)
        self.assertIn("--format",text)

    def test_hold(self):
        def arm(unit):
            return dict(answer=unit,call=dict(input=4,output=2,wall_ns=1))
        rows = dict(plain=arm("mm"),all=arm("in"),lookup=arm("invalid"),search=arm("unit"))
        table = effect({"71":rows},CASES["default"])["71"]
        self.assertEqual(table["plain"]["readback"],"coordinate mismatch")
        self.assertEqual(table["all"]["readback"],"matches mm")
        self.assertEqual(table["lookup"]["readback"],"hold")
        self.assertEqual(table["lookup"]["input"],8)
