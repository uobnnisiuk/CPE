import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from cpe.studio import instruments as io, iterations, prototypes, runtime
from cpe.studio.lineage import Lineage
from study_pieces import assembled


class SourceRevision(unittest.TestCase):
    def test_restoration_is_local_and_conditional(self):
        order = dict(kind="writing",request="Test",files={
            "left.md":"The red door opens automatically when an adult visitor approaches it from the garden.",
            "right.md":"The garden team will be waiting for you at the far end of the covered walkway."})
        for mode in ("weave","recover"):
            cell = SimpleNamespace(mode=mode,log=Mock(),inference_limits=runtime.LARGE,
                                   totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
            responses = iter(["First", '{"need":"check","action":"experiment"}',
                              io.compact(dict(passages=list(order["files"].values()))),
                              '{"sequence":["s2","s1"]}', '{"use":"retain","text":""}',
                              '{"use":"adapt","text":"At 22."}'])
            def infer(*a):
                cell.totals["calls"]+=1
                return next(responses)
            cell.tool = lambda role,device,*args:prototypes.experiment(*args)
            data = iterations.run(cell,order,infer,lambda a,r,f,x:f(),lambda s:io.incident(order,s))
            book = data["attempts"]
            self.assertEqual(len(book),3 if mode=="recover" else 2)
            if mode=="recover":
                self.assertEqual(data["diagnostic"]["verdict"],"Pass")
                self.assertEqual(book[-1]["development"]["retained"],["p1"])
                self.assertEqual(book[-1]["calls"],book[-2]["calls"])
                g = Lineage(**data["trial_graph"])
                root, = g.get(book[0]["candidate"])["parents"]
                assembled(order,g,root,book[1],book[2],[],[])
                self.assertNotIn("22",data["current"])
