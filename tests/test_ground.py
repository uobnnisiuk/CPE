import json
import unittest
import test_e107 as lab
from test_design import ORDER,RIGHT,WRONG
from test_refine import NOTES,EXACT,EXTRA
from test_construct import events
from cpe.studio.ground import checks

TEST = "    return {'a':xs[0]==4,'b':xs[1]==xs[0]}"

class Ground(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_no_dispute(self):
        for seq in [[RIGHT,NOTES,EXACT],[RIGHT,NOTES.replace("solve","given")]]:
            data,r = self.produce("groundcase",seq,ORDER)
            self.assertEqual(r["calls"],len(seq))
            self.assertFalse(events(data,"source-test"))

    def test_comparison(self):
        for d,expr,count in [(WRONG,EXACT,2),(RIGHT,EXTRA,1)]:
            data,r = self.produce("groundcase",[d,NOTES,expr,TEST],ORDER)
            self.assertEqual(r["status"],"Review")
            self.assertNotIn("both four",self.messages[3])
            self.assertNotIn("(assert",self.messages[3])
            self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
            self.assertEqual(len(data["attempts"]),count)
            self.assertEqual(len(events(data,"source-case")),2)

    def test_neither(self):
        data,r = self.produce("groundcase",['{"a":5,"b":3}',NOTES,EXTRA,TEST,EXACT],ORDER)
        self.assertEqual(events(data,"resolution")[0]["choice"],"revised")
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertIn("false",self.messages[-1])

    def test_representation_change(self):
        data,r = self.produce("groundcase",[WRONG,NOTES]+["invalid"]*3+
                              [TEST,"    return {'a':2+2,'b':2*2}"],ORDER)
        self.assertEqual(events(data,"resolution")[0]["choice"],"computed")
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_unmeasured(self):
        for val in [True,{},{"x":1},{"":False}]:
            self.assertIsNone(checks(dict(ok=True,value=val)))
        data,r = self.produce("groundcase",[WRONG,NOTES,EXACT,"    return True",TEST],ORDER)
        self.assertEqual(len(events(data,"source-case")),4)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_no_admission(self):
        from unittest.mock import patch
        from cpe.studio import reinvest
        fits = reinvest.fits
        with patch.object(reinvest,"fits",side_effect=lambda c,v,t:
                          v!=[reinvest.EXPERIMENT] and fits(c,v,t)):
            data,r = self.produce("groundcase",[WRONG,NOTES,EXACT],ORDER)
            self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
            self.assertEqual(events(data,"resolution")[0]["samples"],[])

    def test_disputed_with_one_unmeasurable_row(self):
        base = '{"a":1000001,"b":4}'
        data,r = self.produce("groundcase",[base,NOTES,EXTRA,TEST,TEST],ORDER)
        self.assertEqual(json.loads(data["current"]),json.loads(base))
        self.assertEqual(events(data,"resolution")[0]["choice"],"current")
