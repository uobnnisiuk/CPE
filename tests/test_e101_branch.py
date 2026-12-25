import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cpe.generative.llama import Local
from cpe.plant import Guard, Ledger, Plant, decode, encode, read, save_new
from cpe.studio import branching, runtime


class BranchTests(unittest.TestCase):
    def test_consequences_follow_callers(self):
        layout = {k:dict(uses=v) for k,v in dict(aa=[],bb=["aa"],cc=["bb"],dd=[]).items()}
        self.assertEqual(branching.consequences(layout, ["aa"]), ["aa","bb","cc"])
        self.assertEqual(branching.consequences(layout, ["cc"]), ["cc"])

    def test_line_endings_and_dormant_arity(self):
        code = "def aa(xs):\r    return 2\rdef bb(xs): return aa(xs)"
        files = branching.files(code, dict(aa=dict(start=1,end=2),bb=dict(start=3,end=3)))
        self.assertEqual(files["aa"], "def aa(xs):\n    return 2\n")
        from cpe.generative.equipment import inspect
        specs = [dict(name=name,args=["xs"],uses=[],tests=[dict(args=[[]],expected=2)])
                 for name in ["aa","bb"]]
        bad = code.replace("return aa(xs)", "return aa() if xs else 2")
        self.assertEqual(inspect(bad,specs,linked=True)["verdict"],"Fail")

    def test_fork_and_join(self):
        order = dict(kind="library",request="Size then one more.", linkage="dag/1",
                     files={"note.md":"Count the items."},
                     api=[dict(name=name,purpose="Size plus offset",
                               tests=[dict(args=[[]],expected=i)])
                          for i,name in enumerate(["alpha","bravo"])])
        def intent(route, target):
            return json.dumps(dict(cause="test", route=route, target=target,
                                   design="fix",prediction="passes"))
        replies = iter(["def alpha(xs): return len(xs)\ndef bravo(xs): return alpha(xs)",
                        intent("redesign","all"),
                        "def alpha(xs): return 2\ndef bravo(xs): return len(xs)+1",
                        intent("local","alpha"), "def alpha(xs): return len(xs)"])
        model = SimpleNamespace(profile=Local("q40-8k").profile, count=lambda *a:40,
                                generate=lambda *a:dict(text=next(replies),input=40,output=5))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save_new(root/"input.json",encode(order))
            db = Ledger(Plant(root),"job")
            cell = runtime.Studio(Guard(db,runtime.Sources(root)),model,"fork")
            stats = runtime.execute(cell,order)
            self.assertEqual(stats["status"],"Review")
            self.assertNotIn("permit",db.objects)
            a,b,c = decode(read(db.path/"g3.json"))["material"]["attempts"]
            self.assertEqual(b["lost"], [1])
            self.assertEqual(b["added"], [2])
            self.assertEqual(b["selected"], 1)
            self.assertEqual(c["base"], 2)
            self.assertEqual(c["selected"], 3)
            self.assertEqual(c["sources"]["bravo"],b["sources"]["bravo"])
            self.assertEqual(c["trace"]["passed"],[1,2])
            self.assertEqual(a["trace"]["calls"]["bravo"]["uses"], ["alpha"])
