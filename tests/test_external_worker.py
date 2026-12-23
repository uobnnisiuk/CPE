"""Exercise public-only acceptance through the real isolated Python worker."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


WORKER = Path(__file__).resolve().parents[1]/'cpe/generative/worker.py'
PUBLIC = dict(name='score', args=['xs'], uses=[], spec='Twice the sum.',
              tests=[dict(args=[[1, 2]], expected=6), dict(args=[[]], expected=0)])
FLAT = 'def score(xs): return 2 * sum(xs)'
CALL = 'def score(xs): return 2 * part_1(xs)\n'
PART = 'def part_1(xs): return sum(xs)\n'


class ExternalWorkerTests(unittest.TestCase):
    def grade(self, source, functions=None, **flags):
        payload = dict(source=source, functions=[PUBLIC] if functions is None else functions,
                       external=True)
        payload.update(flags)
        reply = subprocess.run([sys.executable, '-I', '-B', str(WORKER)],
                               input=json.dumps(payload).encode(), env={}, cwd='/',
                               capture_output=True, timeout=6, check=True)
        return json.loads(reply.stdout)

    def test_same_public_cases_for_flat_and_composed(self):
        shared = ('def part_2(xs): return part_1(xs)\n'
                  'def score(xs): return part_2(xs) + part_3(xs)\n'
                  'def part_3(xs): return part_1(xs)\n' + PART)
        for source in (FLAT, PART + CALL, CALL + PART, shared):
            with self.subTest(source=source):
                self.assertEqual(self.grade(source), dict(verdict='Pass', checked=2, errors=[]))

    def test_opt_in_does_not_change_declared_dependencies(self):
        for flag in (False, 1, 'true'):
            with self.subTest(flag=flag):
                self.assertEqual(self.grade(CALL + PART, external=flag)['verdict'], 'Fail')
        internal = dict(name='part_1', args=['xs'], uses=[],
                        tests=[dict(args=[[1, 2]], expected=3)])
        specs = [internal, dict(PUBLIC, uses=['part_1'])]
        self.assertEqual(self.grade(CALL + PART, specs, external=False),
                         dict(verdict='Pass', checked=3, errors=[]))
        self.assertEqual(self.grade(CALL + PART, specs)['verdict'], 'Inconclusive')

    def test_invalid_public_contract(self):
        for change in (dict(name='part_1'), dict(uses=['part_1']), dict(uses=''),
                       dict(args=['part_2']), dict(args=['score']), dict(args=['for']),
                       dict(args='x'), dict(args=['xs', 'xs'], tests=[dict(args=[1, 2], expected=3)]),
                       dict(tests=[]), dict(tests=[dict(args='x', expected=0)]),
                       dict(tests=[dict(args=[], expected=0)])):
            with self.subTest(change=change):
                self.assertEqual(self.grade(FLAT, [dict(PUBLIC, **change)]),
                                 dict(verdict='Inconclusive', checked=0, errors=['invalid test contract']))

    def test_static_rejections(self):
        for source in (
            PART, CALL, CALL + PART + PART, CALL + PART + FLAT,
            'def score(x): return 2 * sum(x)',
            CALL + 'def part_1(x): return sum(x)',
            CALL + 'def part_1(xs, n=1): return sum(xs)',
            FLAT + '\n' + PART,
            FLAT + '\ndef part_2(xs): return part_1(xs)\n' + PART,
            (CALL + PART).replace('part_1', 'part_4'),
            (CALL + PART).replace('part_1', 'other'),
            'def score(xs): return score(xs) if False else 2 * sum(xs)',
            CALL + 'def part_1(xs): return score(xs) if False else sum(xs)',
            CALL + 'def part_1(xs): return part_2(xs)\ndef part_2(xs): return part_1(xs)',
            PART + 'def score(xs): return 2 * sum(map(part_1, [xs]))',
            PART + 'def score(xs): part_1 = sum; return 2 * part_1(xs)',
            CALL + 'def part_1(xs): return (',
            CALL + 'def part_1(xs): import os; return sum(xs)',
            CALL + 'def part_1(xs): return sum(xs) if True else open("ignored")',
            CALL + 'def part_1(xs): return xs.__class__',
            CALL + 'def part_1(xs): return (lambda x: x)(sum(xs))',
            CALL + 'def part_1(xs):\n    def hidden(): return 1\n    return sum(xs)',
            CALL + '@sum\n' + PART,
            'x = 1\n' + CALL + PART,
        ):
            with self.subTest(source=source):
                result = self.grade(source)
                self.assertEqual((result['verdict'], result['checked']), ('Fail', 0), result)

    def test_only_public_failures_are_reported(self):
        for source in ('def score(xs): return 2.0 * sum(xs)',
                       CALL + 'def part_1(xs): return float(sum(xs))'):
            with self.subTest(source=source):
                result = self.grade(source, observe=True)
                self.assertEqual((result['verdict'], result['checked']), ('Fail', 2))
                self.assertEqual([i for i, _ in result['failures']], [1, 2])
                self.assertIn('score args=[[1, 2]] expected=6 actual=6.0', result['errors'][0])

    def test_helper_mutation_stops_observation(self):
        result = self.grade(CALL + 'def part_1(xs): xs.reverse(); return sum(xs)', observe=True)
        self.assertEqual((result['verdict'], result['checked']), ('Fail', 1))
        self.assertEqual(result['failures'], [[1, 'score modified input arguments']])

    def test_helper_execution_is_bounded(self):
        result = self.grade(CALL + 'def part_1(xs):\n    while True: pass')
        self.assertEqual((result['verdict'], result['checked']), ('Inconclusive', 0))
