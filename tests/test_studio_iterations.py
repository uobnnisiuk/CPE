import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from cpe.plant import Halt
from cpe.studio import iterations, runtime
from cpe.studio.lineage import Lineage
from studio_evidence import candidates


class TrialTests(unittest.TestCase):
    def simulate(self, mode, approach="preserve"):
        cell = SimpleNamespace(mode=mode, log=Mock(), times=[], inference_limits=runtime.allocation(mode),
                               totals=dict(calls=0, tools=0, input_tokens=0, output_tokens=0, repairs=0))
        order = dict(kind="writing", request="Draft a notice", files={"a.md": "This is relevant."})
        drafts = iter(["first idea", "bad idea", "first idea"])
        checks = iter(["Pass", "Fail", "Pass"])
        prompts = []

        def infer(action, role, msg, maximum):
            prompts.append(msg["text"])
            cell.totals["calls"] += 1
            if action == "design":
                return ('{"approach":"'+approach+'","risk":"omission","method":"compare",'
                        '"evidence":"This is relevant."}')
            self.assertIn(action, ("draft", "produce"))
            return next(drafts)

        result = iterations.run(cell, order, infer, None, lambda draft: dict(verdict=next(checks)))
        Lineage(**result["trial_graph"]).check()
        self.assertEqual(len(cell.times), 3)
        self.assertEqual(result["current"], "first idea\n")
        self.assertEqual(result["attempts"][1]["reason"], "keep qualified")
        self.assertTrue(result["attempts"][-1]["repeat"])
        self.assertEqual(candidates(result)["trial2"], "bad idea\n")
        return result, prompts

    def test_memory(self):
        _, a = self.simulate("resample")
        _, b = self.simulate("accumulate")
        self.assertEqual(a[0], b[0])
        self.assertNotIn("first idea", "".join(a))
        self.assertIn("first idea", b[1])
        self.assertIn("first idea", b[2])
        self.assertIn("not selected", b[3])
        _, c = self.simulate("accumulate", "replace")
        self.assertIn("first idea", c[1])
        self.assertNotIn("first idea", c[2])

    def test_no_retrospective_pick(self):
        result, _ = self.simulate("resample")
        result["current"] = "bad idea\n"
        with self.assertRaises(Halt):
            candidates(result)
        result["attempts"][-1]["selected"] = 2
        with self.assertRaises(Halt):
            candidates(result)

    def test_selector_identity_blind(self):
        order = dict(kind="argument", request="Prove", files={})
        a, b = [dict(text=t, screen=dict(verdict="Pass")) for t in ("foo", "bar")]
        ask = Mock(return_value='{"choice":"A"}')
        choose = iterations.choose
        self.assertNotEqual(choose(order,a,b,ask)[0], choose(order,b,a,ask)[0])
        self.assertEqual(ask.call_args_list[0], ask.call_args_list[1])
        self.assertEqual(choose(order,a,a,None), (False, "unchanged"))
