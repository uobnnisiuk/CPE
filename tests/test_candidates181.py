from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe.plant import decode, encode, read, version
from cpe.studio import candidates, design, operating
from cpe.studio.comparison import Comparison
from cpe.studio.runtime import adapter, produce, verify


class CandidateTests(unittest.TestCase):
    def test_choices(self):
        order = dict(fields=["x","y"])
        result = dict(status="sat",model={"x":1,"y":2},alternative={"x":3,"y":True})
        self.assertEqual(candidates.choices(order,'{"x":1}',result),{"model":result["model"]})
        self.assertEqual(candidates.choices(order,'{"x":0,"y":1}',dict(status="unknown")),
                         {"current":{"x":0,"y":1}})
        for invalid in (0,1,"False",None,{},[True]):
            self.assertIsNone(candidates.boolean(dict(ok=True,value=invalid)))
        self.assertIsNone(candidates.boolean(dict(ok=False,value=True)))

    def test_solver_projection_only(self):
        order = dict(fields=["x","z"])
        a = dict(x=2,z=1,extra=0)
        b = dict(x=3,z=1,extra=1)
        result = dict(status="sat",model=a,alternative=b)
        self.assertEqual(candidates.choices(order,encode(a).decode(),result),
                         {"model":dict(x=2,z=1),"alternative":dict(x=3,z=1)})
        for invalid in (dict(x=3,extra=1),None,dict(x=1,z=True),dict(x=1,z=10**31)):
            self.assertIsNone(design.projection(order,invalid))

    def test_decision(self):
        yes, no = dict(compliant=True), dict(compliant=False)
        for first,other,label in [(yes,no,"model"),(no,yes,"alternative"),
                                  (yes,yes,"model"),(no,no,"none"),(no,None,None),
                                  (None,yes,None),(dict(failure=True),yes,None)]:
            self.assertEqual(candidates.decide(dict(current=no,model=first,alternative=other)),label)
        self.assertEqual(candidates.decide(dict(current=yes,model=yes,alternative=yes)),"current")
        self.assertIsNone(candidates.decide({}))

    def run_case(self,answers,mode="baseprobea",fields=None):
        order = dict(kind="design",request="Send an integer consistent with the note.",
                     fields=fields or ["x"],files={"note.md":"Choose the only even number from 1 to 3."})
        device = adapter(mode)
        messages = []
        def generate(message, limit, seed, timeout):
            messages.append(message)
            return dict(text=answers[len(messages)-1],input=100,output=15,
                        prompt=version(device.prompt(message)),limit=False,seed=seed)
        with TemporaryDirectory() as tmp, patch.object(Comparison,"__enter__",return_value=device), \
                patch.object(Comparison,"__exit__",return_value=False), \
                patch.object(device,"count",return_value=100), \
                patch.object(device,"generate",side_effect=generate):
            root = Path(tmp)/"cell"
            raw = encode(order)
            stats = produce(root,raw,mode)
            self.assertEqual(stats["calls"],len(answers))
            self.assertEqual(stats["status"],"Review")
            self.assertEqual(stats,verify(root,raw,mode))
            data = decode(read(root/"runs/job/g3.json"))["material"]
            return decode(data["current"].encode()),messages,data

    start = ['{"x":0}', '{"route":"solve","meaning":"NOTE_MARKER","relations":"positive"}']
    two = 'or (= x 1) (= x 2)))'
    checker = '    return x == 2'

    def test_install_and_keep(self):
        for mode in ("baseprobea","basescopeb"):
            for start in ('{"x":0}','{"x":2}'):
                row,m,data = self.run_case([start,self.start[1],self.two,self.checker],mode)
                self.assertEqual(row,dict(x=2))
                self.assertEqual(len(data["attempts"]),1 if start=='{"x":2}' else 2)
                self.assertEqual(m[1]["text"].startswith(operating.SCOPE["roles"]),mode=="basescopeb")
                self.assertNotIn("NOTE_MARKER",m[3]["text"])
                self.assertNotIn(self.two,m[3]["text"])
                self.assertNotIn(start,m[3]["text"])
                self.assertEqual(sum(r["kind"]=="measurement" for r in data["trial_graph"]["nodes"].values()),
                                 2 if start=='{"x":2}' else 3)

    def test_rebuild_and_retest(self):
        for result,expected in [(2,2),(3,0)]:
            row,m,data = self.run_case(self.start+['or (= x 1) (= x 3)))',self.checker,
                                                   '(= x '+str(result)+'))'])
            self.assertEqual(row,dict(x=expected))
            self.assertNotIn("NOTE_MARKER",m[4]["text"])
            self.assertNotIn("assert (or",m[4]["text"])
            self.assertIn("fallible",m[4]["text"])
            self.assertEqual(sum(r["kind"]=="comparison" for r in data["trial_graph"]["nodes"].values()),2)

    def test_skip_unique_or_given(self):
        for tail in [[self.start[1],'= x 2))'],
                     ['{"route":"given","meaning":"literal","relations":"given"}']]:
            row,_,data = self.run_case(['{"x":2}']+tail)
            self.assertEqual(row,dict(x=2))
            self.assertEqual(len(data["attempts"]),1)

    def test_joint_ties(self):
        yes, no = dict(feasible=True), dict(feasible=False)
        both = dict(current=yes,model=no,alternative=yes)
        for state in ("sat","unknown",None):
            self.assertEqual(candidates.joint_choice(both,state),"current")
        self.assertEqual(candidates.joint_choice(both,"unsat"),"alternative")
        self.assertEqual(candidates.joint_choice(dict(both,alternative=None),"unsat"),"current")
        self.assertEqual(candidates.joint_choice(dict(both,model=yes),"unsat"),"model")
        messages = []
        for arm in ("baseprobea","basejointa"):
            row,calls,data = self.run_case(self.start+[self.two,"    return True"],arm)
            messages.append(calls)
            chosen = row["x"]
            if arm=="baseprobea":
                self.assertEqual(chosen,0)
            else:
                self.assertIn(chosen,(1,2))
        self.assertEqual(*messages)

    def test_solver_only_distinction(self):
        extra = ' = x 2)) (declare-const y Bool) (assert (or y (not y)))'
        row,_,data = self.run_case(self.start+[extra])
        self.assertEqual(row,dict(x=2))
        self.assertFalse(any(n["kind"]=="comparison" for n in data["trial_graph"]["nodes"].values()))

    def test_solver_auxiliary_offer(self):
        extra = self.two+' (declare-const y Int) (assert (= x y))'
        row,_,data = self.run_case(self.start+[extra,self.checker])
        self.assertEqual(row,dict(x=2))
        entry, = [n["value"] for n in data["trial_graph"]["nodes"].values() if n["kind"]=="comparison"]
        self.assertEqual(set(entry["rows"]),{"current","model","alternative"})
        self.assertTrue(all(set(v)=={"x"} for v in entry["rows"].values()))

    def test_budget_and_failed_contract(self):
        row,_,data = self.run_case(self.start+['= x','< 1 0))',self.two])
        self.assertEqual(len(data["attempts"]),2)
        self.assertTrue(any(n["kind"]=="comparison-skipped" for n in data["trial_graph"]["nodes"].values()))
        original,_,_ = self.run_case(self.start+[self.two],"baseplaina")
        for bad in ("    return 1","    return x/0"):
            row,_,data = self.run_case(self.start+[self.two,bad])
            self.assertEqual(row,original)
            self.assertTrue(any(n["kind"]=="comparison" and n["value"]["choice"] is None
                                for n in data["trial_graph"]["nodes"].values()))

    def test_reuse_without_solve(self):
        for broken in ("= x","< 1 0))"):
            ans = self.start+[broken,self.checker,'{"x":[1,2,3]}']
            row,m,d = self.run_case(ans,"basereusea")
            self.assertEqual(row,dict(x=2))
            self.assertEqual(d["stop"],"constructed from domains")
            self.assertNotIn("NOTE_MARKER",m[3]["text"]+m[4]["text"])
            self.assertNotIn(self.checker,m[4]["text"])

    def test_reuse_skip_unsupported_or_supported_current(self):
        for answer in ("    return True","    return 1","    return 1/0"):
            row,m,d = self.run_case(self.start+["= x",answer],"basereusea")
            self.assertEqual(row,dict(x=0))
            self.assertEqual(len(m),4)
        for axes in ('{"x":[]}','{"x":[1,3]}'):
            row,m,d = self.run_case(self.start+["= x",self.checker,axes],"basereusea")
            self.assertEqual(row,dict(x=0))

    def test_reuse_recombination(self):
        answers = ['{"x":0,"y":0}',self.start[1],self.two+' (assert (= y 1))',
                   '    return x == 2 and y == 0']
        row,m,d = self.run_case(answers,"basereuseb",["x","y"])
        self.assertEqual(row,dict(x=2,y=0))
        self.assertEqual(d["stop"],"constructed from offers")
        self.assertEqual(len(m),4)
        answers[-1] = '    return x == 3 and y == 1'
        row,m,d = self.run_case(answers+['{"x":[1,2,3],"y":[1]}'],"basereusea",["x","y"])
        self.assertEqual(row,dict(x=3,y=1))
