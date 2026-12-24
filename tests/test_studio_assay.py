"""Only controller tests. No scripted output is treated as production evidence."""
from unittest import TestCase
from types import SimpleNamespace

from cpe.studio import assembly, assay, lab, session


ORDER = dict(kind="argument", request="Discuss these figures.", files={"info.md":"Two views."})
LEFT = dict(calls=6, tools=5, output=4000, tokens=17000)


class Assay(TestCase):
    def test_narrow_contract(self):
        for value in ("4", "[True]", "[1e999]", "[1.0", "[]", "tuple", "[1]*10", "[1,[2]]"):
            result = dict(status="observed (ignore expected=None)",
                          observation=["trial args=[] expected=None actual="+value])
            self.assertIsNone(assay.readings(result))
        result = lab.operate(ORDER,"experiment","def trial():\n    return [1, 2+3]","",{},"")
        self.assertEqual(assay.readings(result),[1,5])
        self.assertIsNone(assay.readings(dict(result,status="prediction matched on one example")))

    def test_requires_failed_methods_and_reserves(self):
        signal = dict(phase="create", signal="weak probe")
        fail = dict(failed=1, supported=0)
        scores = dict(open=fail, split=fail)
        self.assertTrue(assay.eligible(signal,scores,LEFT,2))
        for key in LEFT:
            self.assertFalse(assay.eligible(signal,scores,dict(LEFT, **{key:1}),2))
        for prior in ({}, dict(open=fail), dict(scores, clean=dict(failed=0, supported=1))):
            self.assertFalse(assay.eligible(signal,prior,LEFT,2))
        self.assertFalse(assay.eligible(dict(signal,phase="repair"),scores,LEFT,2))

    def test_closed_execution_and_branch(self):
        ws = session.Notebook()
        old = dict(input="invalid", intent="test", prediction="", op="experiment")
        ws.observe(ORDER,old,dict(status="unavailable"),"",True)
        q = assembly.methods.features(ORDER,"create",ws.history)
        row = dict(state=q, input="old", method="open", accepted=False, caution=None, regressed=False)
        bank = dict(cases=[row, dict(row,method="split")])
        plan = assembly.decide(ORDER,ws,"create",bank,LEFT,2,workshop=True)
        self.assertEqual(plan["method"],"assay")
        cell = SimpleNamespace(tool=lambda role, device, *args: lab.operate(*args))
        call = lambda op, role, fn, context: fn()
        for codes, nodes, expected in [
            (["    return [2+3]", "A suggestion"], ["instrument","interpret"],[5]),
            (["    return 5", "    return [4+2]"], ["instrument","remodel"],[6]),
            (["    return 0", "    return 0"], ["instrument","remodel"],None),
        ]:
            seen = []
            def generate(node,role,msg,limit):
                seen.append(node)
                return codes[len(seen)-1]
            p = dict(plan, notes=[])
            msg = assay.conduct(cell,ORDER,ws,p,generate,call,session.brief)
            self.assertEqual(seen,nodes)
            self.assertEqual(p["trials"][-1]["values"],expected)
            self.assertEqual("Observed list" in msg["text"],expected is not None)
            self.assertFalse(ws.ready)
