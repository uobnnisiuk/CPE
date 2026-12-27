import unittest
import json
import test_e107 as lab
from test_design import ORDER,RIGHT,WRONG
from test_refine import NOTES,EXACT
from test_construct import events
from test_ground import TEST
from cpe.studio import finite

AXES = '{"a":[3,4],"b":[3,4]}'

class Predicates(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_use(self):
        data,r = self.produce("constructive",[WRONG,NOTES,AXES,TEST],ORDER)
        self.assertEqual(r["status"],"Review")
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(len(events(data,"point")),2)
        self.assertNotIn("both four",self.messages[-1])
        self.assertEqual(events(data,"sweep")[0]["result"]["value"],
                         dict(visited=4,matched=1,hits={"a":2,"b":2},first=[4,4]))

    def test_empty_revise(self):
        data,r = self.produce("constructive",[WRONG,NOTES,AXES,
                              "    return {'test':xs[0]==0}",TEST],ORDER)
        self.assertIn("hits",self.messages[-1])
        self.assertEqual(len(events(data,"sweep")),2)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_no_extra(self):
        for seq in ([RIGHT,NOTES,AXES,TEST],[RIGHT,NOTES.replace('solve','given')]):
            data,r = self.produce("constructive",seq,ORDER)
            self.assertFalse(events(data,"sweep"))
            self.assertEqual(len(data["attempts"]),1)

    def test_unsuitable(self):
        data,r = self.produce("constructive",[WRONG,NOTES,'{"a":[],"b":[]}',EXACT],ORDER)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_guard(self):
        for axes in ([],[[1,1]],[[True]],[[1000001]],[list(range(200))]*2):
            self.assertFalse(finite.sweep("def probe(xs): return {}",axes)["ok"])
        for body in ("return {str(xs[0]):True}","return {'a':1}","return {}",
                     "xs.clear(); return {'a':True}","return {'a':open('x')}"):
            self.assertFalse(finite.sweep("def probe(xs): "+body,[[1,2]])["ok"])


class Compact(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_adapter(self):
        self.assertIn("a, = xs",finite.adapter(["a"]))
        self.assertNotIn("class =",finite.adapter(["class"]))
        self.assertNotIn("probe =",finite.adapter(["probe"]))
        self.assertNotIn("x, y",finite.adapter(["x, y"]))

    def test_compose(self):
        data,r = self.produce("compactcase",[WRONG,NOTES,AXES,"    return a==4 and b==a"],ORDER)
        self.assertEqual(r["calls"],4)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(events(data,"sweep")[0]["result"]["value"]["matched"],1)

    def test_strict_boolean_and_revision(self):
        data,r = self.produce("compactcase",[WRONG,NOTES,AXES,"    return 1",
                          "    return a==b and a==4"],ORDER)
        self.assertEqual(r["calls"],5)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(sum(t["result"]["ok"] for t in events(data,"sweep")),1)


class Progress(unittest.TestCase):
    produce = lab.LabIntegration.produce
    wrong = "    x,y = xs\n    return {'a':x==4,'extra':x<4,'pair':x==y}"
    forward = "    return {'first':xs[0],'delta':xs[1]-xs[0]}"

    def test_profile(self):
        value = finite.profile("def probe(xs):\n"+self.wrong,[[3,4],[3,4]])["value"]
        self.assertEqual(value,dict(visited=4,names=["a","extra","pair"],
                                    remaining=[2,0,0],sample=[4,4]))
        self.assertFalse(finite.profile("def probe(xs): return {'x':1}",[[1]])["ok"])

    def test_separate_replay(self):
        data,r = self.produce("progressive",[WRONG,NOTES,AXES,self.wrong,self.forward,TEST],ORDER)
        self.assertNotIn("extra",self.messages[-2])
        self.assertIn("extra",self.messages[-1])
        self.assertIn("delta",self.messages[-1])
        self.assertEqual(len(events(data,"contrast")),1)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_unavailable_and_reset(self):
        data,r = self.produce("progressive",[WRONG,NOTES,AXES,
                            "    return {'x':1}",self.wrong,TEST],ORDER)
        self.assertIn("unavailable",self.messages[-2])
        self.assertNotIn("extra",self.messages[-1])
        self.assertFalse(events(data,"prefix"))
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_keep(self):
        data,r = self.produce("progressive",[RIGHT,NOTES,AXES,TEST],ORDER)
        self.assertEqual(len(data["attempts"]),1)
        self.assertFalse(events(data,"prefix"))


class Composition(unittest.TestCase):
    produce = lab.LabIntegration.produce
    composed = "    return {'a':observed['first']==4,'b':observed['delta']==0}"

    def test_reuse_forward(self):
        data,r = self.produce("reconstruct",[WRONG,NOTES,AXES,Progress.wrong,
            Progress.forward,Progress.wrong,self.composed],ORDER)
        self.assertFalse(events(data,"simulation"))
        self.assertIn(Progress.forward,events(data,"reuse-model")[0]["source"])
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(r["calls"],7)

    def test_build_after_equipment_errors(self):
        fail = "    return {'x':1}"
        data,r = self.produce("reconstruct",[WRONG,NOTES,AXES,fail,fail,Progress.forward,
                            self.composed],ORDER)
        self.assertTrue(events(data,"simulation"))
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_fresh_exit(self):
        data,r = self.produce("reconstruct",[WRONG,NOTES,AXES,Progress.wrong,
            Progress.forward,Progress.wrong,Progress.wrong,Progress.wrong,TEST],ORDER)
        self.assertNotIn("simulate(xs)",self.messages[-1])
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))


class Reports(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_unchanged_report(self):
        body = """    if xs[0]!=4:
        return {'first':False}
    return {'second':xs[1]==xs[0]}"""
        data,r = self.produce("shortcircuit",[WRONG,NOTES,AXES,body],ORDER)
        self.assertEqual((r["calls"],r["status"]),(4,"Review"))
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))
        self.assertEqual(len(events(data,"sweep")),2)
        self.assertEqual([e["tests"] for e in events(data,"point") if e["role"]=="original"],
                         [{"second":True}])

    def test_no_empty_success(self):
        for result in ("{}", "None", "{'v':1}","{' ':True}","{0:False}"):
            src = finite.adapt("def probe(xs):\n    return "+result)
            self.assertFalse(finite.sweep(src,[[1,2]])["ok"])

    def test_do_not_intervene(self):
        data,r = self.produce("shortcircuit",[WRONG,NOTES,AXES,TEST],ORDER)
        self.assertEqual(len(events(data,"sweep")),1)
        self.assertEqual(json.loads(data["current"]),json.loads(RIGHT))

    def test_private_name(self):
        src = "def probe(xs):\n    return predicate(xs)\n\ndef predicate(xs):\n    return {'x':True} if xs[0] else {'y':False}"
        self.assertEqual(finite.sweep(finite.adapt(src),[[0,1]])["value"]["first"],[1])
