import unittest
from unittest.mock import patch
import sqlite3

from cpe.studio.retrieval import CAPABILITIES, PIN, search
from cpe.plant import version


class Retrieval(unittest.TestCase):
    def test_no_implied_fallback(self):
        for text in (None, 5, 'none', '東京', 'whales','x'*161):
            self.assertIsNone(search(text,CAPABILITIES)['chosen'])
        self.assertEqual(search('word',dict(b='word',a='word'))['status'],'tie')
        with patch('sqlite3.connect',side_effect=sqlite3.OperationalError()):
            self.assertEqual(search('rule',CAPABILITIES)['status'],'unavailable')

    def test_frozen_and_literal(self):
        self.assertEqual(version(CAPABILITIES),PIN)
        for docs in (CAPABILITIES,dict(reversed(list(CAPABILITIES.items())))):
            hit = search('"exception" OR *;) --',docs)
            self.assertEqual(hit['terms'],['exception'])
            self.assertEqual(hit['chosen'],'branches')
            self.assertEqual(search('calculation',docs)['rank'],['branches','dependency'])
