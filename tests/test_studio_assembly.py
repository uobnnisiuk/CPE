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
