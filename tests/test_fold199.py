import json
import unittest

import test_e107 as lab
from cpe.studio import folding
from cpe.studio.instruments import incident


MODEL = dict(init="n = 0",event="n += 1",out_size="n",out_twice="2*n")


class Scan(unittest.TestCase):
    def test_projection_follows_request(self):
        for api in (lab.ORDER["api"],lab.ORDER["api"][::-1]):
            order = dict(lab.ORDER,api=api)
            text = folding.render(order,folding.parse(order,json.dumps(MODEL)))
            self.assertEqual(incident(order,text)["verdict"],"Pass")
            self.assertEqual(json.loads(folding.prompt(order)["text"].split("Order data: ")[1]),order)
            wrong = folding.render(order,dict(MODEL,out_twice="n"))
            self.assertEqual(incident(order,wrong)["verdict"],"Fail")

    def test_boundaries(self):
        for value in ("",None,"xs","n) #","n + \\","n,0)","n\n    return (n","return 0","'a'","part_1(x)"):
            self.assertIsNone(folding.render(lab.ORDER,dict(MODEL,out_size=value)))
        for value in ([],dict(MODEL,extra="1"),dict(MODEL,event=True)):
            self.assertIsNone(folding.parse(lab.ORDER,json.dumps(value)))

    def test_existing_worker_keeps_veto(self):
        text = folding.render(lab.ORDER,dict(MODEL,event="n = open(x)"))
        self.assertIsNotNone(text)
        self.assertEqual(incident(lab.ORDER,text)["verdict"],"Fail")


class Bound(unittest.TestCase):
    def test_named_outputs_and_end(self):
        from cpe.studio import bindings
        data = dict(init="n = 0; # start",event="n += 1",finish="result_1 = n\nresult_2 = 2*n")
        self.assertEqual(incident(lab.ORDER,bindings.render(lab.ORDER,data))["verdict"],"Pass")
        for field in bindings.KEYS:
            for s in ("return 0","", "#nothing", "x = xs"," )"):
                self.assertIsNone(bindings.render(lab.ORDER,{**data,field:s}))
