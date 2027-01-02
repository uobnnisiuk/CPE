import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from cpe.plant import Halt, encode, version
from cpe.studio import design, operating
from cpe.studio.comparison import OPERATING, Comparison
from cpe.studio.runtime import adapter, allocation, produce, verify


class OperatingTests(unittest.TestCase):
    def test_conditions(self):
        msg = dict(text="data",format="text",start="(assert (")
        # Preserve the prior arms and check both extensions by name and seed.
        joins = {"base"+style+suffix:("base",style,seed) for style in ("join","weave","bridge","span","block")
                 for suffix,seed in (("a",71),("b",83))}
        self.assertEqual({k:v for k,v in OPERATING.items() if v[1] in ("join","weave","bridge","span","block")},joins)
        expanded = {model+style+suffix for model,styles in
                    (("base",("adapt","compose","falsify","reapply","modeltest","informedtest","informedunit","part","oracle","partprep","oracleprep","leadprep","allocate","redirect","evidence","collect","resume","watch","refocus","legacy","reclaim","contextual","composemap","reframe","tuned","pivotwork","combined","exemplar","selective","handoff","briefing","unitfirst","retune","ifblocked","viable","anchor","earlyanchor","regroup","pairwork","receiver","cohere","concise","adaptwork","linkwork","jointduty","wholeduty","viewduty","readduty","editduty","sampleduty","returnwork","relation","locate","observe","remainder")),("large",("alone","unit","adapt")))
                    for style in styles for suffix in ("a","b")}
        self.assertTrue(expanded.issubset(OPERATING))
        self.assertEqual(len(OPERATING.keys()-joins.keys()-expanded),56)
        for arm, (_,style,seed) in OPERATING.items():
            self.assertIs(operating.condition(style,"draft",msg),msg)
            self.assertEqual(allocation(arm),allocation("basetrans"))
            self.assertEqual(seed,71 if arm.endswith("a") else 83)
        for action in ["roles","constraints"]:
            self.assertIs(operating.condition("plain",action,msg),msg)
            self.assertIs(operating.condition("free",action,msg),msg)
            a = operating.condition("trait",action,msg)
            b = operating.condition("phase",action,msg)
            self.assertEqual(a==b, action=="roles")
            self.assertEqual(a["start"],msg["start"])
            self.assertTrue(b["text"].endswith("\ndata"))

    def test_recovery_scope(self):
        text = "(assert true)"
        for style, left, answers in [(None,5,["unknown","unavailable"]),
                ("plain",5,["unknown","unavailable","sat"]), ("work",5,["invalid"]),
                ("phase",5,["unsat"]), ("trait",5,["sat"]),
                ("free",5,["unavailable","unknown"]), ("plain",3,["unknown","unknown"])]:
            record = []
            def tool(role, spec, source, *engine):
                self.assertEqual((role,source),("L1",text))
                record.append((spec,engine))
                cell.totals["tools"] += 1
                return dict(status=answers[len(record)-1])
            cell = SimpleNamespace(style=style,tool=tool,totals=dict(calls=0,tools=0,output_tokens=0,
                input_tokens=0), inference_limits=dict(allocation("baseplaina"),tools=left+1))
            result = design.query(cell,text,lambda k,r,f,i:f(),lambda *a:None)
            self.assertEqual(len(record),len(answers))
            self.assertEqual(result["status"],answers[-1])
            if len(answers)==3:
                self.assertEqual(record[-1],(operating.RESERVE.spec,()))

    def test_replay(self):
        order = dict(kind="design",request="Send the requested integer using the attached note.",
                     fields=["x"],files={"note.md":"Pick an integer strictly between three and five."})
        for mode in ("baseplaina","basephaseb","baseworka"):
            device = adapter(mode)
            called = []
            def generate(message, limit, seed, timeout):
                called.append(message)
                text = ['{"x":0}','{"route":"solve","meaning":"count","relations":"x = 4"}',
                        '= x 4))'][len(called)-1]
                return dict(text=text,input=120,output=20,prompt=version(device.prompt(message)),
                            limit=False,seed=seed)
            with TemporaryDirectory() as d, patch.object(Comparison,"__enter__",return_value=device), \
                    patch.object(Comparison,"__exit__",return_value=False), \
                    patch.object(device,"count",return_value=120), \
                    patch.object(device,"generate",side_effect=generate):
                root = Path(d)/"cell"
                stats = produce(root,encode(order),mode)
                self.assertEqual(len(called),3)
                self.assertEqual(stats["status"],"Review")
                self.assertEqual(stats,verify(root,encode(order),mode))
                if mode=="basephaseb":
                    self.assertTrue(called[1]["text"].startswith(operating.TRAIT))
                    self.assertTrue(called[2]["text"].startswith(operating.EXECUTION))
                    with self.assertRaises(Halt):
                        verify(root,encode(order),"basephasea")
