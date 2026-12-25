import unittest
from cpe.plant import Halt, encode, version
from cpe.studio import outline, runtime
from cpe.studio.lineage import Lineage


class OutlineTests(unittest.TestCase):
    def setUp(self):
        self.order = dict(kind="writing",request="State when and where.",
                          files={"x.md":"Open daily.","y.md":"West."})
        self.graph = Lineage()
        self.root = self.graph.put("order",version(self.order),scope="fixed")
        self.prior = dict(number=1,text="do not repeat",
                          decision=self.graph.put("retain",1,[self.root],scope="provisional"))
        self.msgs = []

    def run_plan(self,*responses):
        replies = iter(responses)
        def infer(action,role,msg,maximum):
            self.msgs.append(msg["text"])
            obj = next(replies)
            return encode(obj).decode() if type(obj)==dict else obj
        return outline.develop(self.order,self.prior,self.graph,self.root,infer,
                               lambda action,role,fn,context: fn())

    def test_independent_units(self):
        text,_,state = self.run_plan(dict(questions=["When?","Where?"]),
                                     dict(sentence="Open daily.",sources=["x.md"]),
                                     dict(sentence="Visit the west.",sources=["y.md"]))
        self.assertEqual(text,"Open daily. [x.md]\nVisit the west. [y.md]\n")
        self.assertNotIn("do not repeat",str(self.msgs))
        self.assertNotIn("Open daily.",self.msgs[0])
        self.assertEqual(self.graph.get(state["assembly"])["value"]["output"],version(text))
        self.graph.withdraw(state["slots"]["0"],"test")
        with self.assertRaises(Halt):
            self.graph.get(state["assembly"])
        self.graph.get(state["slots"]["1"])

    def test_missing_or_unbound(self):
        for row in [dict(sentence="Claim.",sources=["other.md"]),
                    dict(sentence="From x.md",sources=["x.md"]),
                    dict(sentence="Injected [x.md]",sources=["y.md"]),
                    dict(sentence="Two\nlines",sources=["x.md"]),
                    dict(sentence="Unsupported.",sources=[{}])]:
            self.assertIsNone(outline.answer(self.order,["What?"],0,
                                             lambda *a:encode(row).decode()))

    def test_partial(self):
        text,_,state = self.run_plan(dict(questions=["When?","Where?"]),"invalid",
                                    dict(sentence="West.",sources=["y.md"]))
        self.assertEqual(state["finding"]["omitted"],[0])
        self.assertEqual(text,"West. [y.md]\n")
        self.assertIsNone(state["lease"])

    def test_no_jobs_fresh_attempt(self):
        text,_,state = self.run_plan(dict(questions=["When?","when?"]),"fresh attempt")
        self.assertEqual(text,"fresh attempt\n")
        self.assertFalse(state["slots"])
        self.assertEqual(runtime.allocation("spacious"),runtime.allocation("outline"))

    def test_replay_binds_proposal_and_actual_answer(self):
        from study_discovery import trace_outline
        calls,operations = [],[]
        replies = iter([dict(questions=["When?","Where?"]),
                        dict(sentence="Daily.",sources=["x.md"]),
                        dict(sentence="West.",sources=["y.md"])])
        def infer(node,role,msg,limit):
            reply = encode(next(replies)).decode()
            calls.append(dict(node=node,message=msg,maximum=limit,response=dict(text=reply)))
            return reply
        def dispatch(action,role,fn,inputs):
            operations.append(dict(action=action,role=role,inputs=version(inputs)))
            return fn()
        text,_,dev = outline.develop(self.order,self.prior,self.graph,self.root,infer,dispatch)
        item = dict(text=text,development=dev)
        def check():
            return trace_outline(self.order,self.graph,self.root,self.prior,item,calls,operations)
        self.assertEqual(check()[1]["links"],[["x.md"],["y.md"]])
        calls[-1]["response"]["text"] = calls[1]["response"]["text"]
        with self.assertRaises(Halt):
            check()

    def test_shared_dependency_traces_and_expires(self):
        replies = iter([dict(questions=["When?","Where?"]),
                        dict(premises=["s1","s2"],implication="tentative inference"),
                        dict(sentence="Daily.",sources=["x.md"]),
                        dict(sentence="West.",sources=["y.md"])])
        def infer(node,role,msg,limit):
            if node=="address":
                self.assertIn("tentative inference",msg["text"])
            return encode(next(replies)).decode()
        _,_,dev = outline.develop(self.order,self.prior,self.graph,self.root,infer,
                                  lambda action,role,fn,inputs:fn(),relate=True)
        shared = dev["finding"]["dependency"]
        self.assertEqual(self.graph.get(shared)["value"]["premises"][1],
                         dict(file="y.md",quote="West."))
        self.graph.withdraw(shared,"invalidated assumption")
        for ref in [*dev["slots"].values(),dev["assembly"]]:
            with self.assertRaises(Halt):
                self.graph.get(ref)
        self.graph.get(self.prior["decision"])

    def test_invalid_reference_cannot_be_shared(self):
        for ids in (["s1","s1"],["s3"],[],[{}]):
            reply = encode(dict(premises=ids,implication="claim")).decode()
            self.assertIsNone(outline.connect(self.order,["What?"],lambda *a:reply))
