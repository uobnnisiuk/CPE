import unittest
import test_e107 as lab
from cpe.studio import blocks, runtime
from test_construct import events
from test_shape207 import draft

XS = ([4,6,1,-1,8],[-2,5,3,6,4,10],[2,2,5],[])
BASE = ("def levels(xs): return [x*2 for x in xs]\n"
        "def sums(xs): return [x+1 for x in xs]\n")


def order(inc):
    return dict(kind="library",linkage="dag/1",request="Return levels and two-item sums.",
        files={"input.md":"Include a short final pair."},
        api=[dict(name=k,purpose=k,tests=[dict(args=[x],expected=y) for x,y in zip(XS,ys,strict=True)])
             for k,ys in (("levels",[[v*2 for v in x] for x in XS]),
                       ("sums",[[sum(row[i:i+2]) for i in range(0,len(row),2)] for row in inc]))])


class Blocks(unittest.TestCase):
    produce = lab.LabIntegration.produce

    def test_receipt_and_preservation(self):
        spec = order([[x+1 for x in xs] for xs in XS])
        d = draft(BASE,spec)
        edit,body = next(blocks.propose(spec,d))
        self.assertTrue(edit["retained"])
        self.assertEqual((edit["width"],edit["reduce"]),(2,"sum(part)"))
        m = draft(body,spec)
        self.assertEqual(m["screen"]["verdict"],"Pass")
        self.assertEqual(m["units"]["part_1"],d["units"]["sums"].replace("def sums(","def part_1("))
        self.assertEqual(m["units"]["levels"],d["units"]["levels"])
        d["trace"]["conditions"][4]["result"] += "..."
        self.assertFalse(list(blocks.propose(spec,d)))

    def test_use_another_supplier(self):
        spec = order([[2*x for x in xs] for xs in XS])
        d = draft(BASE,spec)
        edit,body = next(blocks.propose(spec,d))
        self.assertFalse(edit["retained"])
        self.assertEqual(edit["provider"],"levels")
        self.assertEqual(draft(body,spec)["screen"]["verdict"],"Pass")

    def test_unidentified_and_no_free_slot(self):
        self.assertIsNone(blocks.width([dict(args=[[1,2,3,4,5,6]],expected=[1,2])]*2))
        self.assertIsNone(blocks.keep_body(BASE.splitlines()[1],"sums",{"part_1","part_2","part_3"}))
        spec = order([[x+1 for x in xs] for xs in XS])
        for t in spec["api"][1]["tests"]:
            t["expected"] = []
        self.assertFalse(list(blocks.propose(spec,draft(BASE,spec))))

    def test_after_ordinary_calls_only(self):
        spec = order([[x+1 for x in xs] for xs in XS])
        d,r = self.produce("baseblocka",[BASE]*5,spec)
        self.assertEqual((r["status"],r["calls"]),("Review",5))
        proposal, = events(d,"salvage")
        self.assertEqual(proposal["edit"]["kind"],"block")
        self.assertEqual(runtime.allocation("baseblocka"),runtime.allocation("baseunita"))
