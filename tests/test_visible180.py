from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import encode, version
from cpe.studio.comparison import Comparison
from cpe.studio.design import ADOPT
from cpe.studio.runtime import adapter, produce, verify


class OfferTests(unittest.TestCase):
    def capture(self, mode, formula, decision):
        order = encode(dict(kind="design",request="Return a single count using the attached note.",
                            fields=["x"],files={"note.md":"Return exactly four elements."}))
        device = adapter(mode)
        called = []
        def generate(message, limit, seed, timeout):
            called.append((message,limit,seed))
            text = ['{"x":0}', '{"action":"formalize","instruction":"derive","file":"a.py","xs":"[]"}',
                    '{"route":"solve","meaning":"count","relations":"x = 4"}', formula,
                    '{"action":"'+decision+'","instruction":"select","file":"a.py","xs":"[]"}'][len(called)-1]
            return dict(text=text,input=120,output=20,prompt=version(device.prompt(message)),
                        limit=False,seed=seed)
        with TemporaryDirectory() as d, patch.object(Comparison,"__enter__",return_value=device), \
                patch.object(Comparison,"__exit__",return_value=False), \
                patch.object(device,"count",return_value=120), \
                patch.object(device,"generate",side_effect=generate):
            root = Path(d)/"cell"
            stats = produce(root,order,mode)
            self.assertEqual(stats["status"],"Review")
            self.assertEqual(stats,verify(root,order,mode))
            self.assertEqual(len(called),5)
            return called

    def test_existing_offer(self):
        old, new = [self.capture(mode,"= x 4))","adopt") for mode in ("basefreea","basevisiblea")]
        self.assertEqual(old[:-1],new[:-1])
        self.assertEqual(old[1][0]["text"].count(ADOPT),1)
        self.assertEqual(old[-1][1:],new[-1][1:])
        self.assertIn("adopt",old[-1][0]["schema"]["properties"]["action"]["enum"])
        self.assertNotIn(ADOPT,old[-1][0]["text"])
        self.assertEqual(dict(old[-1][0],text=old[-1][0]["text"]+ADOPT),new[-1][0])

    def test_no_offer(self):
        old, new = [self.capture(mode,"= x 4)) (assert (= x 2))","finish")
                    for mode in ("basefreeb","basevisibleb")]
        self.assertEqual(old,new)
        self.assertNotIn("adopt",new[-1][0]["schema"]["properties"]["action"]["enum"])
        self.assertNotIn(ADOPT,new[-1][0]["text"])
