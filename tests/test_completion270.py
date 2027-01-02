import unittest
import test_e107 as lab
from test_construct import events
from test_duties250 import SIZE, TWICE, WRONG
from cpe.studio import runtime


class Completion(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_local_work_after_real_assembly(self):
        mode = "baseviablea"
        self.assertEqual(runtime.allocation(mode),runtime.allocation("baseretunea"))
        m,r = self.produce(mode,[SIZE,WRONG,TWICE])
        self.assertEqual((r["calls"],r["status"]),(3,"Review"))
        self.assertEqual(events(m,"duty-review"),[dict(action="assemble",pending=["twice"],slot=3)])
        self.assertEqual([x["plan"]["route"] for x in m["attempts"]],["assemble","isolateunit"])
        self.assertIn(SIZE,m["current"])
        self.assertEqual(len(events(m,"duty-result")),2)

    def test_fallback_only_when_the_missing_partner_has_no_future_slot(self):
        for damaged in (["?",WRONG,"?"],["?","?","?"],[WRONG,"?","?"]):
            m,r = self.produce("baseviableb",damaged+[lab.GOOD])
            self.assertEqual((r["calls"],r["status"]),(4,"Review"))
            self.assertEqual(events(m,"duty-review")[0]["action"],"whole")
            self.assertFalse(events(m,"duty-assembly"))
            self.assertEqual(len(events(m,"duty-result")),3)
            self.assertEqual(m["attempts"][0]["plan"]["route"],"direct")

    def test_fill_gap_then_finish_second_work_and_keep_no_op_cases(self):
        for responses in ([WRONG,"?",TWICE,SIZE],["?","?",SIZE,TWICE],
                          [SIZE,"?","?",lab.GOOD],[SIZE,TWICE]):
            m,r = self.produce("baseviablea",responses)
            self.assertEqual((r["calls"],r["status"]),(len(responses),"Review"))
            self.assertFalse(events(m,"duty-review"))
        m,r = self.produce("baseretunea",[SIZE,WRONG,TWICE])
        self.assertEqual(len(events(m,"duty-result")),3)
        self.assertFalse(events(m,"duty-review"))
