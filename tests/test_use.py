import json
import unittest

import test_e107 as lab
from test_modeling import ORDER, SQL, NEW, choose, check, nodes
from cpe.studio import runtime


def decide(action):
    return json.dumps(dict(effect="Reconsider Z.",action=action))


class Use(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_unchanged_complete_proposal(self):
        self.assertEqual(runtime.allocation("outcome"),runtime.allocation("carry"))
        d,r=self.produce("outcome",[lab.ANSWER,choose("direct"),decide("ready")],ORDER)
        self.assertEqual(r["status"],"Review")
        self.assertEqual(d["stop"],"proposed complete")
        self.assertEqual(len(d["attempts"]),1)

    def test_actual_work_only(self):
        d,r=self.produce("outcome",[lab.ANSWER,choose("direct"),decide("replace"),
                                    NEW,decide("ready")],ORDER)
        self.assertEqual(d["current"],NEW+"\n")
        self.assertNotIn(lab.ANSWER,self.messages[3])
        self.assertIn("Reconsider Z.",self.messages[3])
        self.assertNotIn("Reconsider Z.",self.messages[4])
        self.assertNotIn(lab.ANSWER,self.messages[4])
        self.assertIn(NEW,self.messages[4])
        self.assertEqual(len(nodes(d,"replacement")),1)

    def test_changed_attempt_same_selection(self):
        d,r=self.produce("outcome",[lab.ANSWER,choose("direct"),decide("replace"),"Tiny."],ORDER)
        self.assertEqual((d["current"],d["stop"]),(lab.ANSWER+"\n","unchanged selection"))
        self.assertEqual(len(nodes(d,"use")),1)

    def test_measurement_retained(self):
        d,r=self.produce("outcome",[lab.ANSWER,choose("sql"),SQL,check("apply"),NEW,
                                     decide("replace"),lab.ANSWER,decide("ready")],ORDER)
        self.assertIn("Observed table:",self.messages[4])
        self.assertNotIn("Observed table:",self.messages[5])
        self.assertIn("Observed table:",self.messages[6])
        self.assertNotIn(NEW,self.messages[6])
        self.assertEqual(d["stop"],"proposed complete")

    def test_return_to_agent(self):
        d,r=self.produce("outcome",[lab.ANSWER,choose("direct"),decide("investigate"),
                                     lab.command("finish")],ORDER)
        self.assertEqual(d["stop"],"agent")
