import json
import unittest
import test_e107 as lab
from cpe.studio import runtime, use
from test_modeling import ORDER, NEW, choose, nodes


def verdict(finding,actual="all entries",source="Describe."):
    return json.dumps(dict(source=source,item=actual,result="Check the scope.",finding=finding))


class Readback(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_same_initial_contract(self):
        self.assertEqual(runtime.allocation("audiencefirst"),runtime.allocation("readback"))
        d,r = self.produce("readback",[lab.ANSWER,choose("direct"),verdict("ready")],ORDER)
        prompt = self.messages[0]
        self.assertEqual((r["calls"],d["stop"]),(3,"proposed complete"))
        self.assertTrue(nodes(d,"use")[0]["judgement"]["grounded"])
        self.assertFalse(nodes(d,"replacement"))
        self.produce("audiencefirst",[lab.ANSWER,choose("direct"),
                     json.dumps(dict(effect="Works.",action="ready"))],ORDER)
        self.assertEqual(prompt,self.messages[0])

    def test_real_words_can_support_revision(self):
        d,_ = self.produce("readback",[lab.ANSWER,choose("direct"),verdict("extra"),
             NEW,verdict("ready","next step")],ORDER)
        self.assertEqual(d["current"],NEW+"\n")
        self.assertEqual(len(nodes(d,"replacement")),1)

    def test_quote_is_not_a_conflict(self):
        for response in (verdict("conflict","imaginary"),verdict("extra",source="fabricated"),
                         verdict("missing","all entries"),verdict("unknown")):
            r = use.readback(ORDER,dict(text=lab.ANSWER,screen={}),lambda *a:response)
            self.assertEqual(r["action"],"investigate")
        real = use.readback(ORDER,dict(text=lab.ANSWER,screen={}),
                            lambda *a:verdict("missing","ABSENT","Short memo."))
        self.assertEqual(real["action"],"replace")
