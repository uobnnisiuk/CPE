import unittest
from unittest.mock import patch
from cpe.plant import Halt, version
from cpe.studio import experience


class Preparation(unittest.TestCase):
    order = {"kind":"library","linkage":"dag/1"}

    def test_version_and_binding(self):
        before = version(self.order)
        card = experience.prepared(self.order)
        message = dict(format="python", text="original", start="def test(xs):")
        self.assertIs(experience.advise(None,message),message)
        sent = experience.advise(card,message)
        self.assertEqual(sent,dict(message,text=card["advice"]+"\noriginal"))
        self.assertEqual(message["text"],"original")
        self.assertEqual(version(self.order),before)
        card["origin"].clear()
        self.assertTrue(experience.prepared(self.order)["origin"])

    def test_denied(self):
        for order in (dict(kind="library"),dict(kind="design",linkage="dag/1")):
            with self.assertRaises(Halt):
                experience.prepared(order)
        with patch.dict(experience.SCAN,advice="override"):
            with self.assertRaises(Halt):
                experience.prepared(self.order)
        with patch.object(experience,"SCAN_REVIEW",None):
            with self.assertRaises(Halt):
                experience.prepared(self.order)
