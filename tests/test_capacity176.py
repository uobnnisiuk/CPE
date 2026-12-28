import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cpe.generative.llama import Local, approved
from cpe.plant import Halt, encode, version
from cpe.studio.runtime import allocation, adapter, produce, verify
from cpe.studio.comparison import ARMS, Comparison, policy
from test_e107 import ORDER, GOOD


class Capacity(unittest.TestCase):
    def test_limits_and_separation(self):
        self.assertEqual(len(ARMS), 12)
        self.assertEqual(adapter("translate").profile, Local("q40-8k").profile)
        for suffix, calls in (("whole", 3), ("unit", 3), ("free", 5), ("trans", 5)):
            for model in ("base", "mid", "large"):
                mode = model + suffix
                self.assertEqual(allocation(mode), allocation("base"+suffix))
                self.assertEqual(allocation(mode)["calls"], calls)
                self.assertEqual(allocation(policy(mode))["calls"], 10)
                with self.assertRaises(Halt):
                    approved(adapter(mode).profile)
                with self.assertRaises(Halt):
                    Local(mode)

    def test_prefix_and_replay(self):
        msg = dict(format="python", text="Return.", start="def run(xs):")
        for mode in ("basewhole", "midunit", "largeunit"):
            device = adapter(mode)
            prompt = device.prompt(msg)
            self.assertEqual(prompt, Local().prompt(msg) if mode=="basewhole" else
                             Local().prompt(msg).replace("```python", "<think>\n\n</think>\n\n```python"))
            def generate(message, limit, seed, timeout):
                return dict(text=GOOD, input=40, output=5, prompt=version(device.prompt(message)),
                            limit=False, seed=seed)
            with TemporaryDirectory() as d, patch.object(Comparison, "__enter__", return_value=device), \
                    patch.object(Comparison, "__exit__", return_value=False), \
                    patch.object(device, "count", return_value=40), \
                    patch.object(device, "generate", side_effect=generate):
                root = Path(d)/"cell"
                stats = produce(root, encode(ORDER), mode)
                self.assertEqual(stats["status"], "Review")
                self.assertEqual(stats["calls"], 1)
                self.assertEqual(stats, verify(root, encode(ORDER), mode))
                with self.assertRaises(Halt):
                    verify(root, encode(ORDER), "midwhole")
