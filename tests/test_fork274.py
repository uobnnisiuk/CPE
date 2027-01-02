"""No model process. Check the actual requests at both sides of a reserved slot."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import decode, encode, read, version
from cpe.studio.runtime import Comparison
from study_fork274 import trial
from test_e107 import ORDER, GOOD
from test_duties250 import SIZE, TWICE, WRONG
from test_workpiece272 import OLD


class Fork(unittest.TestCase):
    def setUp(self):
        self.requests = []
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.area = Path(stack.enter_context(TemporaryDirectory()))

        def generate(device,msg,maximum,seed,timeout):
            self.requests.append((maximum,seed))
            return dict(input=50,output=10,seed=seed,prompt=version(device.prompt(msg)),
                        text=next(self.replies))

        for name,fn in (("__enter__",lambda x:x),("__exit__",lambda *a:None),
                        ("count",lambda *a:50),("generate",generate)):
            stack.enter_context(patch.object(Comparison,name,fn))

    def path(self,replies,share=None):
        self.replies = iter(replies)
        mode = "baseanchora" if share else "baseretunea"
        root = self.area/mode
        meter,cut = trial(root,encode(ORDER),mode,self.area/(mode+".json"),share)
        self.assertEqual(next(self.replies,None),None)
        return cut,decode(read(root/"runs/job/g3.json"))["material"]

    def test_one_prefix_two_fresh_tails(self):
        cut,_ = self.path(OLD+[GOOD])
        self.assertEqual(cut["state"]["remaining"]["calls"],2)
        _,data = self.path([WRONG,GOOD],cut)
        self.assertEqual(self.requests,[(900,71),(900,72),(900,73),(1600,74),(1600,74),(1600,75)])
        self.assertEqual(data["attempts"][2]["selected"],1)
        self.assertEqual(data["attempts"][3]["plan"]["target"],"all")

    def test_reject_changed_observation_before_generating(self):
        cut,_ = self.path(OLD+[GOOD])
        cut["state"]["operations"] = "changed"
        with self.assertRaises(RuntimeError):
            self.path([],cut)
        self.assertEqual(len(self.requests),4)

    def test_no_second_run_for_an_ordinary_success(self):
        cut,_ = self.path([SIZE,TWICE])
        self.assertIsNone(cut)
        self.assertEqual(len(self.requests),2)
