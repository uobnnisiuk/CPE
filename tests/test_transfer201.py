"""Synthetic receipts only. Unit tests never invoke the CLI."""
import unittest
from copy import deepcopy
from unittest.mock import patch

from cpe.plant import Halt, digest, encode, version
from inspect_transfer201 import cad, check, coordinates, handoff, study

HEADER = "Ref,Val,Package,PosX,PosY,Rot,Side\n"
INCH = HEADER+"X3,demo,MARK,1.500000,-0.25,90,top\nX2,demo,MARK,0.196850,-0.444882,0,top\n"
MM = HEADER+"X2,demo,MARK,5,-11.3,0,top\nX3,demo,MARK,38.1,-6.35,90,top\n"
HELP = {k:'--'+k+' [default: "'+v+'"]' for k,v in
        [("units","in"),("side","both"),("format","ascii")]}
DATA = {"version":"7.0.11","options":HELP,"in":INCH,"default":INCH,"mm":MM}


class Transfer(unittest.TestCase):
    def test_actual_values_and_order(self):
        expected = {"X3":[38100,6350,90],"X2":[5000,11300,0]}
        self.assertEqual(coordinates(MM,"mm"),expected)
        self.assertEqual(coordinates(INCH,"in"),expected)
        self.assertNotEqual(coordinates(INCH,"mm"),expected)
        self.assertIsNone(coordinates(INCH,None))

    def test_shape(self):
        for old,new in (("X2","X3"),("top","bottom"),("PosY","PosX"),
                        ("5,-11","NaN,-11"),("90,top","0,top"),("MARK","other")):
            self.assertIsNone(coordinates(MM.replace(old,new),"mm"))
        self.assertIsNone(coordinates(MM+MM,"mm"))

    def test_metadata_cannot_substitute_for_measurement(self):
        record = study(DATA.get)
        origin = record["origins"]["mm"]
        pin = record["pins"]["mm"]
        other = MM.replace("5,-11","6,-11")
        changed = dict(origin,output=digest(other.encode()))
        self.assertEqual(handoff(origin,pin,"mm",other,HELP),"hold")
        self.assertEqual(handoff(changed,version(changed),"mm",other,HELP),"hold")
        for item in ("version","binary","args","fixture","output"):
            altered = dict(origin)
            del altered[item]
            self.assertEqual(handoff(altered,version(altered),"mm",MM,HELP),"hold")
        self.assertEqual(handoff(None,None,"mm",MM,HELP),"hold")
        self.assertEqual(handoff(origin,None,"mm",MM,HELP),"hold")

    def test_unconfirmed_source(self):
        wrong = study({"version":"9.0.0"}.__getitem__)
        self.assertEqual(wrong["calls"],1)
        self.assertEqual(set(wrong["summary"]["readback"].values()),{"hold"})
        missing = study(dict(DATA,options=None).get)
        self.assertEqual(missing["summary"]["readback"]["default"],"hold")
        self.assertEqual(missing["summary"]["readback"]["mm"]["source_unit"],"mm")

    def test_offline(self):
        with patch.object(cad,"observe",side_effect=AssertionError("offline")):
            result = study(DATA.get)
            self.assertIs(result["qualified"],False)
            check(encode(result))
            changed = deepcopy(result)
            changed["pins"]["default"] = result["pins"]["in"]
            with self.assertRaises(Halt):
                check(encode(changed))
