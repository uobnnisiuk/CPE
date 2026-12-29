import unittest

from cpe.studio import emission, salvage
from study_salvage204 import screen
from test_emission202 import ORDER, BAD
from test_pool203 import BASE


def draft(text,n=1):
    return dict(screen(ORDER,text,n),selected=1)


class Connections(unittest.TestCase):
    def test_unused_lists_unrelated_names(self):
        for buffers in (["cold","hot"],["hot","cold"]):
            model = dict(init="cold = []\nhot = []\nz = 0",
                         event=f"z += x\n{buffers[0]}.append(z)\n{buffers[1]}.append(x)")
            work = [draft(BASE),draft(emission.render(ORDER,model),2)]
            plans = list(salvage.options(ORDER,work))
            self.assertEqual(len(plans),2)
            for plan,source in plans:
                donor = draft(source,3)
                if buffers==plan["edit"]["buffers"]:
                    break
            self.assertEqual(plan["inputs"],[2])
            self.assertEqual(donor["trace"]["passed"],[1,2,4])
            plan,text = next(salvage.options(ORDER,work+[donor]))
            self.assertEqual(plan["edit"]["kind"],"transfer")
            self.assertEqual(plan["inputs"],[1,3])
            merged = draft(text)
            self.assertEqual(merged["screen"]["verdict"],"Pass")
            self.assertEqual(merged["units"]["indices"],work[0]["units"]["indices"])
            self.assertFalse(list(salvage.options(ORDER,[merged])))

    def test_incompatible_dependency(self):
        one = draft("def part_1(xs): return []\ndef sums(xs): return part_1(xs)\n"
                    "def indices(xs): return [i for i,x in enumerate(xs) if x<0]+part_1(xs)")
        two = draft("def part_1(xs): return [sum(xs[:i+1]) for i in range(len(xs))]\n"
                    "def sums(xs): return part_1(xs)\ndef indices(xs): return []",2)
        self.assertEqual(one["trace"]["passed"],[2,3,4])
        self.assertEqual(two["trace"]["passed"],[1,2,4])
        self.assertFalse(list(salvage.joins(ORDER,one,two)))

    def test_time(self):
        body = ("def sums(xs):\n    count = 0\n    for x in xs:\n        count += x\n"
                "    a = [count for i in range(len(xs))]\n    return a\n"
                "def indices(xs): return [i for i,x in enumerate(xs) if x<0]")
        plan,text = next(salvage.options(ORDER,[draft(body)]))
        self.assertEqual(plan["edit"]["kind"],"time")
        self.assertEqual(draft(text)["screen"]["verdict"],"Pass")
        for change in ("count + i","i"):
            self.assertFalse(list(salvage.bindings(ORDER,draft(body.replace("[count","["+change)))))

    def test_local(self):
        source = BAD.replace("return []","sums = []; return sums",1)
        plan,text = next(salvage.options(ORDER,[draft(source)]))
        self.assertEqual(plan["edit"]["kind"],"local")
        self.assertTrue(salvage.observed(draft(text)))
        for bad in ("local_sums = 1; return sums","return sums(xs)","return [sums for y in xs]"):
            self.assertFalse(list(salvage.unshadow(ORDER,draft(source.replace("return sums",bad)))))

    def test_no_new_hypothesis(self):
        self.assertFalse(list(salvage.options(ORDER,[draft(BAD)])))
        self.assertFalse(list(salvage.options(dict(ORDER,linkage="other"),[draft(BAD)])))
        data = draft(BASE)
        data["trace"]["conditions"][0]["result"]="unobserved"
        self.assertFalse(salvage.observed(data))
