import unittest

from cpe.plant import Halt, version
from cpe.studio import exhibit, runtime
from cpe.studio.lineage import Lineage


class ExhibitTests(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="argument",request="Assess the observations.",files={})
        self.table = dict(labels={"r2":"(1, 2)","r1":"(1, 1)"},payload={"r1":8,"r2":7},
                          status="recorded",contract=version(self.order))

    def test_preserve_exact_pairs(self):
        self.assertEqual(exhibit.display(self.table),"(1, 1) -> 8\n(1, 2) -> 7")
        self.table["labels"]["r1"] = "headline"
        self.assertFalse(exhibit.display(self.table))

    def test_use_or_omit(self):
        for op in ("include","omit"):
            replies = iter(['{"meaning":"keys","limits":"here","comparison":"test","use":"'+op+'"}',
                            "Partial conclusion"])
            result = exhibit.write(self.order,dict(program="test",report=self.table),self.table,
                                   lambda *args:next(replies))
            if op=="include":
                self.assertEqual(result[0],"Partial conclusion\n(1, 1) -> 8\n(1, 2) -> 7")
            else:
                self.assertIsNone(result)

    def test_mismatched_contract(self):
        self.table["contract"] = "obsolete"
        with self.assertRaises(Halt):
            exhibit.write(self.order,{},self.table,None)

    def test_old_exhibit_on_new_primary(self):
        graph = Lineage()
        p = graph.put("prototype","v1",scope="test")
        observed = graph.put("measurement",dict(status="recorded",contract=version(self.order),
                             artifact=version("v1")),[p],scope="test")
        other = graph.put("exhibit",self.table,[p],scope="test")
        with self.assertRaises(Halt):
            exhibit.expose(None,None,graph,self.order,observed,None,other)
        self.assertEqual(runtime.allocation("exhibit"),runtime.allocation("longtrial"))

    def test_repeat_uses_same_projection(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from cpe.studio import compose, instruments as io, iterations, prototypes
        from study_discovery import assembly

        first = "This initial answer needs work."
        scope = '{"question":"why","method":"measure","action":"%s"}'
        interpretation = '{"meaning":"indices","limits":"finite","comparison":"min","use":"include"}'
        code = "    d = {}\n    for x in range(3):\n        d[x]=x+2\n    return {'m': min(d.values())}"
        text = "Each row is valid for these inputs. The least result is two and the index is zero."
        responses = iter([first,scope%"new", code, interpretation,text,
                          scope%"reuse",interpretation,text])
        calls, tools = [], []
        cell = SimpleNamespace(mode="exhibit",log=Mock(),inference_limits=runtime.EXTENDED,
            totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
        def infer(node,role,msg,n):
            value = next(responses)
            calls.append(dict(node=node,message=msg,maximum=n,response=dict(text=value)))
            cell.totals["calls"] += 1
            return value
        def tool(role,spec,*args):
            device = prototypes.DEVICE if spec==prototypes.DEVICE.spec else compose.DEVICE
            output = prototypes.experiment(*args) if device==prototypes.DEVICE else compose.explore(*args)
            tools.append(dict(device=device.identity,result=output))
            cell.totals["tools"] += 1
            return output
        cell.tool = tool
        data = iterations.run(cell,self.order,infer,lambda a,b,f,d:f(),lambda s:io.incident(self.order,s))
        g = Lineage(**data["trial_graph"])
        book = data["attempts"]
        root, = g.get(book[0]["candidate"])["parents"]
        self.assertEqual(len(tools),2)
        self.assertEqual(book[1]["text"],book[2]["text"])
        self.assertIn("0 -> 2",book[2]["text"])
        assembly(self.order,g,root,book[0],book[1],calls[1:5],tools)
        assembly(self.order,g,root,book[1],book[2],calls[5:],[])
