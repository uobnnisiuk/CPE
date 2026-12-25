import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from cpe.plant import Halt, version
from cpe.studio import instruments as io, iterations, prototypes, runtime, weave
from cpe.studio.lineage import Lineage


class WeaveTests(unittest.TestCase):
    def test_order(self):
        data = dict(s1={},s2={},s3={})
        plan = weave.arrange(dict(request="Report"),data,
                             lambda *a:'{"sequence":["s2","s2","s1"]}')
        self.assertEqual(plan,["s2","s1","s3"])

    def test_render(self):
        row = dict(file="r.md",quote="One fact. Two facts.")
        self.assertEqual(weave.render(row,dict(use="retain",text="modified")),
                         "One fact. [r.md]\nTwo facts. [r.md]")
        for s in ("missing","omit","adapt"):
            self.assertEqual(weave.render(row,dict(use=s,text="Bad. [else.md]")),"")

    def test_assemble_and_check(self):
        order = dict(kind="writing",request="Test",files={"left.md":"The door opens.",
                                                            "right.md":"Find the bench."})
        cell = SimpleNamespace(mode="weave",log=Mock(),inference_limits=runtime.LARGE,
                               totals=dict(calls=0,tools=0,input_tokens=0,output_tokens=0,repairs=0))
        responses = iter(["First", '{"need":"check","action":"experiment"}',
                          '{"passages":["The door opens.","Find the bench."]}',
                          '{"sequence":["s2","s1"]}', '{"use":"retain","text":""}',
                          '{"use":"adapt","text":"You can enter."}'])
        cell.tool = lambda role,device,*args:prototypes.experiment(*args)
        data = iterations.run(cell,order,lambda *a:next(responses),lambda a,r,f,x:f(),
                              lambda s:io.incident(order,s))
        self.assertEqual(data["current"],"Find the bench. [right.md]\nYou can enter. [left.md]\n")
        self.assertEqual(data["terminal"],"limit")
        graph = Lineage(**data["trial_graph"])
        ref = data["attempts"][1]["development"]["finding"]["steps"][0]["observation"]
        self.assertEqual(len(weave.inputs(order,graph,ref)),2)
        with self.assertRaises(Halt):
            weave.inputs(dict(order,request="Different"),graph,ref)
