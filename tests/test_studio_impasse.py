from types import SimpleNamespace
from unittest import TestCase

from cpe.plant import Halt, encode
from cpe.studio import impasse, session


class Recast(TestCase):
    def setUp(self):
        self.ws = session.Workspace()
        self.check = dict(verdict="Fail",errors=["wrong result"], checked=1)
        self.left = dict(tokens=8192, calls=2, tools=1, output=1400)
        self.history = dict(failed_repeats=1)
        self.order = dict(kind="maintenance",request="make values uppercase",
                          files={"module.py":"def up(values):\n    return values # OLD",
                                 "a.md":"keep spaces"}, examples=[{"args":[["b"]],"expected":["B"]}])
        self.ws.save("bad",self.check)

    def test_guarded(self):
        def activate():
            return impasse.stalled(self.ws,self.left,1,self.history)
        self.assertFalse(activate())
        self.ws.save("bad",self.check)
        self.assertTrue(activate())
        for key in self.left:
            self.assertFalse(impasse.stalled(self.ws,dict(self.left,**{key:0}),1,self.history))
        self.assertFalse(impasse.stalled(self.ws,self.left,0,self.history))
        self.assertFalse(impasse.stalled(self.ws,self.left,1,dict(failed_repeats=0)))
        self.ws.save("bad",dict(self.check,verdict="Pass"))
        self.assertFalse(activate())

    def test_invalid_source(self):
        pins = SimpleNamespace(raw={impasse.SLOT:b"{}"})
        with self.assertRaises(Halt):
            impasse.installed(SimpleNamespace(guard=SimpleNamespace(pins=pins)))
        self.ws.shelf["v1"]="drift"
        with self.assertRaises(Halt):
            impasse.prepare(self.order,self.ws,lambda *_:self.fail(),0)

    def test_scope(self):
        def infer(action, role, msg, maximum):
            self.assertEqual(role,"L3")
            self.assertNotIn("OLD",msg["text"])
            return encode(dict(request="r",algorithm="a",walkthrough="w",**{"a.md":"s"})).decode()
        head,msg = impasse.prepare(self.order,self.ws,infer,0)
        self.assertEqual(head,msg["start"])
        self.assertEqual(head,"def up(values):\n")
        self.assertIn("keep spaces",msg["text"])
        self.assertNotIn("OLD",msg["text"])
        self.assertIn("Tentative",msg["text"])
        head,msg = impasse.prepare(self.order,self.ws,lambda *_:'{"approve":true}',1)
        self.assertNotIn("Tentative",msg["text"])
        self.assertIsNone(self.ws.history[-1]["observation"]["proposal"])
        self.assertEqual(len(self.ws.versions),1)
