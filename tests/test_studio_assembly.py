"""Control and provenance tests only. Production uses no scripted responses."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cpe.generative.llama import Local
from cpe.plant import HERE, Halt, decode, digest, read, version
from cpe.studio import assembly, methods, runtime, session


ORDER = dict(kind="argument", request="Evaluate the estimate.",
             files={"a.md":"A claim.", "b.md":"Another claim."})
LEFT = dict(calls=6, tools=5, tokens=16000, output=3200)


class Assembly(TestCase):
    def setUp(self):
        self.ws = session.Notebook()
        self.source = read(HERE/methods.SLOT)

    def test_experience_is_closed(self):
        from learn_methods import BASE, harvest
        self.assertEqual(digest(self.source), methods.APPROVED)
        self.assertEqual(decode(self.source), harvest(BASE))
        fields = {"input", "evidence", "era", "state", "method", "accepted", "regressed",
                  "caution", "calls", "delivered"}
        for sample in decode(self.source)["cases"]:
            self.assertEqual(sample.keys(), fields)
            self.assertEqual(sample["state"].keys(), {"phase","distributed","executable","signal"})

    def test_withdrawal_and_drift(self):
        pins = SimpleNamespace(raw={methods.SLOT:self.source})
        model = Local("q40").profile
        methods.install(pins, model, runtime.EXTENDED)
        with self.assertRaises(Halt):
            methods.install(pins, model, runtime.BUDGET)
        with self.assertRaises(Halt):
            methods.install(pins, {**model,"id":"other"}, runtime.EXTENDED)
        with patch.object(methods, "APPROVED", None), self.assertRaises(Halt):
            methods.install(pins, model, runtime.EXTENDED)
        pins.raw[methods.SLOT] += b" "
        with self.assertRaises(Halt):
            methods.install(pins, model, runtime.EXTENDED)

    def test_filter_self_phase_device_and_conflicts(self):
        q = methods.features(ORDER, "create", [])
        case = dict(input="a", method="direct", state=q, accepted=True,
                    caution=None, regressed=False)
        cases = [case, dict(case, accepted=False), dict(case, input=version(ORDER)),
                 dict(case, state=dict(q, phase="repair")), dict(case, state=dict(q, executable=True)),
                 dict(case, input="b", caution="held"), dict(case, state=dict(q, distributed=True))]
        match = methods.recall(dict(cases=cases), ORDER, q)
        self.assertEqual(len(match["cases"]), 3)
        self.assertEqual(match["scores"]["direct"],
                         dict(orders=2, supported=0, failed=1, cautions=1, regressions=0))
        self.assertIsNone(methods.recall(None, ORDER, q))

    def test_dynamic_dependencies_and_reserves(self):
        self.ws.record("experiment", {"input":"trial"}, {"status":"unavailable"})
        q = methods.features(ORDER, "create", self.ws.history)
        memory = dict(cases=[dict(input="x", state=q, accepted=False, method="split",
                                  caution=None, regressed=False)])
        def plan(bank=memory, **limits):
            return assembly.decide(ORDER, self.ws, "create", bank, dict(LEFT, **limits), 4)
        self.assertEqual(plan(None)["stages"], ["design", "write", "check"])
        self.assertEqual(plan()["stages"], ["design", "alternative", "write", "check"])
        self.assertEqual(plan(calls=2)["omitted"], ["alternative"])
        for resource in ("calls","tools","tokens","output"):
            self.assertEqual(plan(**{resource:0})["stages"], ["write","check"])
        self.ws.save("bad", {"verdict":"Fail"})
        self.assertEqual(methods.features(ORDER, "create", self.ws.history), q)
        with self.assertRaises(Halt):
            assembly.decide(ORDER, self.ws, "inspect", memory, LEFT, 4)

    def test_analysis_is_not_an_instruction_or_a_verdict(self):
        self.ws.save("invalid", {"verdict":"Fail"})
        self.ws.save("invalid", {"verdict":"Fail"})
        plan = assembly.decide(ORDER, self.ws, "repair", None, LEFT, 4)
        msg = assembly.prepare(ORDER, self.ws, plan, lambda *_:"<|forged", session.brief)
        self.assertIsNone(msg)
        self.assertEqual(plan["notes"][0]["scope"], "withheld")
        self.assertFalse(self.ws.ready)
        self.ws.save("another", {"verdict":"Fail"})
        with self.assertRaises(Halt):
            assembly.prepare(ORDER, self.ws, plan, None, session.brief)

    def test_realized_technique_and_recovery(self):
        from learn_methods import extract
        ws = dict(versions=[dict(check={"verdict":"Pass"})],
                  decisions=[dict(state={"phase":"create"}, notes=[dict(role="design", name=None)]),
                             dict(state={"phase":"inspect"}, view="fresh")])
        rows = list(extract({"workspace":ws}, {"stages":["draft","forecast","consider"]}, True, True))
        self.assertEqual([r[1] for r in rows], ["direct","hold"])
        case = dict(input="x", method="edit", state=methods.features(ORDER, "inspect", []),
                    accepted=True, caution=None, regressed=True)
        match = methods.recall(dict(cases=[case]), ORDER, case["state"])
        self.assertEqual(match["scores"]["edit"]["supported"], 0)

    def test_changed_instrument_status(self):
        for observation in ({"status":"invalid sample"}, {"scope":"unavailable"}):
            state = methods.features(ORDER, "create", [dict(operation="test", observation=observation)])
            self.assertEqual(state["signal"], "weak probe")

    def test_transfer_success_and_failure_without_order_text(self):
        from json import dumps
        self.ws.record("experiment", {"input":"trial"}, {"status":"unavailable"})
        sample = dict(input="other", method="paired", state=methods.features(ORDER,"create",self.ws.history),
                      accepted=True, caution=None, regressed=False)
        def compose(sample):
            return assembly.decide(ORDER, self.ws, "create", dict(cases=[sample]), LEFT, 4)
        self.assertEqual(compose(sample)["stages"][:2], ["design","alternative"])
        plan = compose(dict(sample, accepted=False))
        self.assertEqual(plan["stages"][:2], ["premises","alternative"])
        row = dict(source="b.md",quote="Another claim",meaning="hypothesis 1",rival="hypothesis 2",
                   distinction="some experiment")
        for wrong in (dict(row, source="a.md"), dict(row, approved=True), dict(row, quote="approximation"),
                      dict(row, meaning=row["rival"])):
            self.assertIsNone(assembly.bind(ORDER,dumps(wrong)))
        def infer(stage, role, msg, cap):
            if stage == "premises":
                return dumps(row)
            self.assertIn("b.md / Another claim",msg["text"])
            self.assertNotIn("hypothesis 1",msg["text"])
            return "Independent analysis"
        prompt = assembly.prepare(ORDER,self.ws,plan,infer,session.brief)
        self.assertEqual(plan["notes"][0]["anchor"]["digest"], version(ORDER["files"]["b.md"]))
        self.assertIn("hypothesis 1",prompt["text"])
        self.assertIn("Independent analysis",prompt["text"])
