import unittest
from types import SimpleNamespace

from cpe.plant import Halt, version
from cpe.studio import iterations, pieces, runtime
from cpe.studio.lineage import Lineage
from studio_evidence import candidates


class WorkTests(unittest.TestCase):
    def test_revision_and_expiration(self):
        g, b = Lineage(), pieces.Board()
        ask = g.put("question","why",scope="open")
        b.change(g,ask,"add","a",[])
        b.change(g,ask,"add","b",[])
        old, kept = b.leases["p1"], b.slots["p2"]
        b.change(g,ask,"edit p1","c",[])
        self.assertEqual(b.read(g),dict(p1="c",p2="b"))
        self.assertEqual(kept,b.slots["p2"])
        with self.assertRaises(Halt):
            g.get(old)
        b.change(g,ask,"drop p1",None,[])
        self.assertEqual(b.read(g),{"p2":"b"})
        b.change(g,ask,"restart",None,[])
        self.assertFalse(b.read(g))
        g.check()

    def test_matching_ceiling(self):
        self.assertEqual(runtime.allocation("pieces"),runtime.allocation("spacious"))
        self.assertEqual(runtime.allocation("longtrial")["calls"],12)
        cell = SimpleNamespace(inference_limits=runtime.LARGE,totals=dict(
            calls=21,tools=14,input_tokens=1000,output_tokens=900))
        self.assertTrue(pieces.room(cell,3,1))
        self.assertFalse(pieces.room(cell,3,2))
        self.assertFalse(pieces.room(cell,4,1))
        self.assertEqual(pieces.stop(cell,[{"repeat":True}]*3,None),"two repeated products")

    def test_retention_with_nested_loop(self):
        cell = SimpleNamespace(mode="pieces",inference_limits=runtime.LARGE,log=SimpleNamespace(
            send=lambda *a, **kw:None),totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
        order = dict(kind="argument",request="Give two reasons.",files={})
        replies = iter(["Unclear",'{"need":"why","action":"add"}',"First step.",
                        '{"need":"how","action":"add"}',"Second step.",
                        '{"need":"check","action":"assemble"}','{"need":"fix","action":"edit p1"}',
                        "New start.",'{"need":"test","action":"assemble"}',
                        '{"need":"done","action":"finish"}'])
        def infer(*args):
            cell.totals["calls"] += 1
            return next(replies)
        run = iterations.run(cell,order,infer,lambda a,r,fn,c:fn(),lambda _:dict(verdict="Fail"))
        self.assertEqual(run["current"],"New start.\nSecond step.\n")
        self.assertEqual(run["attempts"][2]["development"]["retained"],["p2"])
        Lineage(**run["trial_graph"]).check()

    def test_old_grade_boundary(self):
        book = [dict(number=i,selected=i,text=str(i)) for i in range(1,6)]
        record = dict(attempts=book,first="1",current="5")
        self.assertEqual(candidates(record,"pieces")["trial4"],"4")
        with self.assertRaises(Halt):
            candidates(record,"longtrial")
        book[4]["selected"] = 2
        with self.assertRaises(Halt):
            candidates(record,"spacious")

    def test_stale_measurement(self):
        g, b = Lineage(), pieces.Board()
        ref = g.put("prototype","old",scope="local")
        b.evidence = g.put("measurement",dict(artifact=version("old"),contract=version({}),
                            status="recorded"),[ref],scope="local")
        with self.assertRaises(Halt):
            b.view(g,dict(kind="argument",request="New question",files={}))
