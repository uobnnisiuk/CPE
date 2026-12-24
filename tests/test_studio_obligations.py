import unittest

from cpe.plant import Halt, encode
from cpe.studio import desk, obligations


class TestAllocation(unittest.TestCase):
    def test_selection_is_a_pointer_not_an_edit(self):
        request = "Recommend a course. Count each option in a table. Include all Tuesday results."
        order = dict(kind="investigation", request=request, files={"notes.md":"# Title\nAttached."})
        before = encode(order)
        brief = desk.briefing(order)
        self.assertEqual(obligations.ask(request)["schema"]["properties"]["primary"]["enum"], ["1","2","3"])
        chosen = obligations.bind(request,'{"primary":"2","related":"3","extent":"many"}')
        data = obligations.focus(brief,request,chosen)
        self.assertNotIn("Recommend",data)
        self.assertIn("Count each option in a table.",data)
        self.assertIn("Include all Tuesday results.",data)
        self.assertIn("Attached.",data)
        self.assertIn(request,brief)
        self.assertEqual(before,encode(order))
        with self.assertRaises(Halt):
            obligations.focus(brief+"!",request+"!",chosen)

    def test_out_of_contract(self):
        for bad in ('{}','{"primary":"0","related":"none","extent":"many"}',
                    '{"primary":"1","related":"none","extent":"many","approve":true}',
                    '{"primary":"1","related":"2","extent":"one"}',
                    '{"primary":"1","related":"none","extent":"ok"}'):
            with self.assertRaises(Halt):
                obligations.bind("One clause",bad)
        note = obligations.bind("One clause",'{"primary":"1","related":"none","extent":"unclear"}')
        self.assertEqual(note["selected"],{"1":"One clause"})
