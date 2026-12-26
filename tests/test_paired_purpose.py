import json
import unittest
from unittest.mock import patch

import test_e107 as lab
from test_modeling import ORDER
from test_purpose import intent, action
from cpe.plant import Halt, encode
from cpe.studio.lineage import Lineage
from cpe.studio import purpose
from cpe.studio.workshop import brief
from paired_purpose import compare, intervention
from study_workshop import ordered


class SealedDiagnostics(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def setUp(self):
        self.m,_=self.produce("purpose",[lab.ANSWER,intent(),"Reading",action("patch","gap"),
                      lab.ANSWER,"Reading",action()],ORDER)
        self.g=Lineage(**self.m["trial_graph"])
        record = next(n["value"] for n in ordered(self.g) if n["kind"]=="distance")
        self.raw=encode(ORDER)
        self.calls = [dict(message=dict(format="text",text=brief(ORDER)),seed=71),{},{},
                      dict(node="distance"),dict(node="revise-patch",maximum=840,state="ok",
                      message=purpose.writer(ORDER,record,"patch"),seed=75)]
    def test_normal_and_recovered(self):
        plan=intervention(self.raw,self.g,self.m,self.calls)
        self.assertEqual(plan[0]["seed"],75)
        self.calls.insert(4,dict(node="revise-patch",state="fault",seed=75))
        self.calls[-1]["seed"]=76
        self.assertEqual(intervention(self.raw,self.g,self.m,self.calls)[0]["seed"],76)
        self.calls[-1]["message"]["text"]+=" change"
        with self.assertRaises(Halt):
            intervention(self.raw,self.g,self.m,self.calls)

    def test_no_live_fallback_or_resample(self):
        events=b"".join(json.dumps(dict(event="Inference",details=x)).encode()+b"\n" for x in self.calls)
        with patch("paired_purpose.trial",return_value={"product":""}) as trial:
            with self.assertRaises(Halt):
                compare("t",self.raw,self.g,self.m,events,{"samples":{}},{},{},{},False)
            trial.assert_not_called()
            samples={}
            compare("t",self.raw,self.g,self.m,events,None,{},samples,{},True)
            self.assertEqual(trial.call_count,4)
            self.assertEqual(samples["t-patch"]["public"]["verdict"],"Fail")
