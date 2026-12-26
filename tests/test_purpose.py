import json
import unittest

import test_e107 as lab
from test_modeling import ORDER, SQL, nodes
from cpe.plant import Halt
from cpe.studio import purpose,runtime


def intent(method="sources"):
    return json.dumps(dict(outcome="Explain.",conditions="Original only.",question="Check.",method=method))


def action(op="submit",state="met",unit="1"):
    return json.dumps(dict(preserve="Conditions.",gap="Check.",evidence="Describe.",delta="None.",
                          next="Verify.",unit=unit,state=state,action=op))


class Progress(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_separate_readback(self):
        d,r=self.produce("purpose",[lab.ANSWER,intent(),"Reading",action()],ORDER)
        self.assertEqual(runtime.allocation("purpose"),runtime.allocation("carry"))
        self.assertNotIn(lab.ANSWER,self.messages[1])
        self.assertIn(lab.ANSWER,self.messages[2])
        self.assertNotIn(ORDER["request"],self.messages[2])
        self.assertNotIn("Original only.",self.messages[2])
        self.assertEqual(nodes(d,"distance")[0]["quote_in"],["request"])
        self.assertEqual((d["stop"],r["calls"],r["status"]),("proposed complete",4,"Review"))

    def test_uncertain_return_to_open_agent(self):
        d,r=self.produce("purpose",[lab.ANSWER,intent(),"Unknown",action("submit","unknown"),
                                     lab.command("finish")],ORDER)
        self.assertEqual(d["stop"],"agent")
        self.assertEqual(len(d["attempts"]),1)

    def test_repeated_text(self):
        old="Alpha here.\n\nAlpha here. Next value is 3.5 or more."
        self.assertEqual(purpose.edit(ORDER,old,"2","Bravo."),"Alpha here.\n\nBravo. Next value is 3.5 or more.\n")
        with self.assertRaises(Halt):
            purpose.edit(ORDER,old,"9","No.")

    def test_change_and_remeasure(self):
        original=lab.ANSWER+"\n\nOld assertion."
        d,r=self.produce("purpose",[original,intent(),"Stale",action("patch","gap","2"),
                       "New assertion.","Changed",action()],ORDER)
        self.assertEqual(d["current"],lab.ANSWER+"\n\nNew assertion.\n")
        self.assertEqual(len(nodes(d,"distance")),2)
        self.assertEqual(nodes(d,"change")[0]["diff"][0][0],"replace")
        self.assertEqual(r["calls"],7)

    def test_compute_observe_and_restore(self):
        previous="A sufficiently long replacement for the first draft that also contains information about the original subject."
        d,r=self.produce("purpose",[lab.ANSWER,intent("sql"),SQL,"Reading",
                                     action("rebuild","gap"),previous,"Changed",action("restore","gap")],ORDER)
        self.assertEqual(d["current"],lab.ANSWER+"\n")
        self.assertEqual(d["stop"],"restored")
        self.assertTrue(nodes(d,"test-result")[0]["available"])
        self.assertIn("Observed table:",self.messages[4])
        self.assertNotIn("Observed table:",self.messages[3])

    def test_observation_after_failed_measurement(self):
        d,r=self.produce("purpose",[lab.ANSWER,intent(),"Reading",action("sql","unknown"),
                                     "1 FROM bad","Reading",action("explore","unknown"),
                                     lab.command("finish")],ORDER)
        self.assertFalse(nodes(d,"test-result")[0]["available"])
        self.assertEqual(d["stop"],"agent")
        self.assertEqual(len(nodes(d,"distance")),2)

    def test_explanation_only_changes_the_decision_context(self):
        answers=[lab.ANSWER,intent(),"Reading",action("patch","gap","1"),
                 lab.ANSWER,"Reading",action()]
        a,_=self.produce("purpose",answers,ORDER)
        base=self.messages
        b,_=self.produce("respond",answers,ORDER)
        self.assertEqual(a["current"],b["current"])
        self.assertEqual(runtime.allocation("purpose"),runtime.allocation("respond"))
        self.assertEqual(len(base),len(self.messages))
        for i,(left,right) in enumerate(zip(base,self.messages,strict=True)):
            if i in (3,6):
                self.assertTrue(right.startswith(left+"\nYour JSON controls"))
                self.assertIn("Available now: submit, patch, rebuild, explore",right)
            else:
                self.assertEqual(left,right)
