import json
import unittest

from cpe.plant import Halt, version
from cpe.studio import relations
from cpe.studio.lineage import Lineage


class RelationTests(unittest.TestCase):
    def sample(self, choice):
        g = Lineage()
        parts,checks = {},{}
        api = []
        groups = [("first",[1],"Pass"),("second",[2],"Fail"),("other",["a"],"Pass"),
                  ("unknown",[3],"Inconclusive")]
        for name,xs,status in groups:
            api.append(dict(name=name,tests=[dict(args=[xs])]))
        order = dict(request="Sample",files={},api=api)
        root = g.put("order",version(order),scope="fixed")
        for name,xs,status in groups:
            parts[name] = g.put("part",dict(name=name,text="source "+name),[root],scope="draft")
            checks[name] = g.put("unit_test",dict(verdict=status,errors=["observed"]),[parts[name]],scope="test")
        def infer(node,role,msg,limit):
            self.assertEqual(msg["schema"]["properties"]["reference"]["enum"],["first","-"])
            self.assertNotIn("source first",msg["text"])
            return json.dumps(dict(reference=choice,reason="cause",difference="diff",algorithm="plan"))
        row = dict(parts=parts,checks=checks)
        links = relations.rediscover(order,root,g,row,["second","unknown"],infer,lambda a,b,f,c:f())
        self.assertEqual(list(links),["second"])
        g.check()
        with self.assertRaises(Halt):
            g.get(checks["second"])
        for k in ("first","other","unknown"):
            g.get(checks[k])
        return g,checks,links["second"]

    def test_reference(self):
        g,t,r = self.sample("first")
        self.assertEqual(g.get(r)["value"]["example"]["source"],"source first")
        g.withdraw(t["other"],"unrelated")
        g.get(r)
        g.withdraw(t["first"],"stale eligibility")
        with self.assertRaises(Halt):
            g.get(r)

    def test_no_unbound_source(self):
        for choice in ("-","other","unknown","second"):
            g,_,r = self.sample(choice)
            self.assertNotIn("example",g.get(r)["value"])
