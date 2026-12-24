"""Mechanism checks only. No injected scores enter a measured campaign."""
import unittest

from cpe.plant import Halt
from study_e77 import check_offsets, curve


class TrialAccounting(unittest.TestCase):
    def test_eligibility_clock(self):
        steps = [dict(calls=1, tools=1),dict(calls=3, tools=2)]
        calls = [dict(elapsed_ns=10)] * 3
        tools = [dict(elapsed_ns=1)] * 3
        check_offsets([12,35], steps, calls, tools, 37)
        for times in ([10,35], [12,32], [12,36], [12,12], [12], [12,34.5]):
            with self.assertRaises(Halt):
                check_offsets(times, steps, calls, tools, 36)

    def test_same_denominator_and_carry(self):
        early = dict(calls=1,tools=1,input=5,output=10,tokens=15,decision_ns=3,
                     selected_pass=True,any_pass=True)
        later = dict(early,calls=2,tools=2,tokens=25,decision_ns=10,selected_pass=False)
        samples = [dict(trials=[early]),dict(trials=[early,later]),dict(trials=[])]
        first = curve(samples,"tokens",16)
        self.assertEqual(first["orders"],3)
        self.assertEqual(first["observed"],2)
        self.assertEqual(first["selected_pass"],2)
        final = curve(samples,"round",3)
        self.assertEqual(final["orders"],3)
        self.assertEqual(final["selected_pass"],1)
        self.assertEqual(final["any_pass"],2)
        self.assertEqual(final["totals"]["tokens"],40)
        self.assertEqual(curve(samples,"decision_ns",2)["observed"],0)
