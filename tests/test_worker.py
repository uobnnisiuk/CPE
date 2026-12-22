"""Negative controls for the isolated Python equipment."""
import json
import subprocess
from pathlib import Path
import sys
import unittest


class WorkerTests(unittest.TestCase):
    def grade(self, code, extra=None):
        f = dict(name='fold', args=['xs'], uses=[], spec='Sum squares',
                 tests=[dict(args=[[1, 2]], expected=5), dict(args=[[1]], expected=1)])
        specs = [f] if not extra else [f, extra]
        payload = json.dumps(dict(source=code, functions=specs)).encode()
        script = Path(__file__).resolve().parents[1]/'cpe/generative/worker.py'
        reply = subprocess.run([sys.executable, '-I', '-B', str(script)], input=payload,
                               timeout=6, capture_output=True, check=True)
        verdict = json.loads(reply.stdout)
        self.assertEqual(set(verdict), {'checked', 'errors', 'verdict'})
        return verdict

    def test_accept(self):
        source = 'def fold(xs): return sum(x*x for x in sorted(xs,key=lambda y:-y))'
        self.assertEqual(self.grade(source), dict(checked=2, errors=[], verdict='Pass'))

    def test_calls(self):
        g = dict(name='total', args=['x'], uses=['fold'], spec='Compute sum of squares',
                 tests=[dict(args=[[2, 3]], expected=13)])
        source = 'def fold(xs): return sum(x*x for x in xs)\ndef total(x): return '
        self.assertEqual(self.grade(source+'fold(x)', g)['verdict'], 'Pass')
        self.assertEqual(self.grade(source+'sum(i*i for i in x)', g)['verdict'], 'Fail')
        g['uses'] = []
        self.assertEqual(self.grade(source+'fold(x)', g)['verdict'], 'Fail')

    def test_type_and_diagnostics(self):
        out = self.grade('def fold(xs): return 5 if len(xs)==2 else True')
        self.assertEqual(out['verdict'], 'Fail')
        self.assertIn('expected=1', out['errors'][0])
        self.assertIn('actual=True', out['errors'][0])

    def test_refusals(self):
        for statement in ('import os', 'print(xs)', 'return xs.__class__', 'open("ignored")',
                          'eval("0")', 'return 5\ndef extra(): return 0', 'return (',
                          'xs.clear()\n    return 5', 'return 5 if len(xs)>1 else 1.0'):
            with self.subTest(statement=statement):
                self.assertEqual(self.grade('def fold(xs):\n    '+statement)['verdict'], 'Fail')

    def test_budget(self):
        self.assertNotEqual(self.grade('def fold(xs):\n    while True: pass')['verdict'], 'Pass')
