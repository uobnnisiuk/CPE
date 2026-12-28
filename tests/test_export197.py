"""Offline checks only. Do not require or invoke CAD during unit tests."""
import unittest
from unittest.mock import patch

from cpe.plant import Halt, encode
from inspect_export197 import VERSION, assess, check, study, options

HEADER = "Ref,Val,Package,PosX,PosY,Rot,Side\n"
ROW = '"X1","demo","MARK",25.4,-12.7,90,top\n'
CASES = {"version":VERSION,"mm":HEADER+ROW,"in":HEADER+ROW.replace("25.4,-12.7","1,-0.5")}


CASES["default"] = CASES["in"]
CASES["options"] = {k:'--'+k+' [default: "'+v+'"]'
                    for k,v in (("side","both"),("format","ascii"),("units","in"))}


class Position(unittest.TestCase):
    def test_extract(self):
        lines = '\n'.join('  '+v.replace(' [',' ignore me [') for v in CASES["options"].values())
        self.assertEqual(options(lines),CASES["options"])
        self.assertIsNone(options(lines+'\n'+lines))
        self.assertIsNone(options(lines.replace('units','command')))

    def test_envelope(self):
        self.assertEqual(assess(None),"unknown")
        for bad in (HEADER,HEADER+ROW+ROW,ROW,HEADER+ROW.replace("90","NaN"),
                    HEADER+ROW.replace("top","top,"),HEADER+'"X1'):
            self.assertEqual(assess(bad),"malformed")
        for old,new in [("X1","X2"),("top","bottom"),("90","0"),("MARK","X")]:
            self.assertEqual(assess(HEADER+ROW.replace(old,new)),"metadata mismatch")
        self.assertEqual(assess(HEADER+ROW.replace("-12","12")),"coordinate mismatch")
        self.assertEqual(assess(CASES["mm"]),"matches mm")
        self.assertEqual(assess(CASES["in"]),"coordinate mismatch")

    def test_stop_before_inputs(self):
        for info in [None,"7.0.10"]:
            result = study({"version":info}.__getitem__)
            self.assertEqual(result["calls"],1)
            self.assertEqual(result["observations"]["mm"],"unknown")
            with self.assertRaises(Halt):
                check(encode(result))

    def test_integrity(self):
        result = study(CASES.get)
        self.assertEqual(result["calls"],5)
        self.assertIs(result["qualified"],False)
        with patch("inspect_export197.observe",side_effect=AssertionError("offline")):
            check(encode(result))
        result["facts"]["mm"] += "\n"
        with self.assertRaises(Halt):
            check(encode(result))

    def test_bad_negative_control(self):
        for broken in (CASES["mm"],HEADER+ROW.replace("-12.7","-0.5"),None):
            result = study(dict(CASES,**{"in":broken}).get)
            with self.assertRaises(Halt):
                check(encode(result))
