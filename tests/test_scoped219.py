"""Regression tests from public examples only. The saved reply replaces inference."""
import unittest

import test_e107 as lab
from cpe.studio import scoped
from study_relations205 import material, selected


class ScopedReuse(unittest.TestCase):
    def test_same_drafts_rewired_in_runtime(self):
        for block in "ab":
            order,ds = material(218,"q1",block,None)
            studio = lab.LabIntegration()
            data,stats = studio.produce("basereapply"+block,[ds[0]["text"]],order)
            self.assertEqual(stats["status"],"Review")
            self.assertEqual(len(studio.messages),1)
            first,last = data["attempts"]
            self.assertEqual(last["lost"],[])
            self.assertEqual(last["screen"]["verdict"],"Pass")
            self.assertIsNone(scoped.source(order,last))
            node, = [n["value"] for n in data["trial_graph"]["nodes"].values()
                     if n["kind"]=="scope-test"]
            self.assertEqual(node["choice"],"combined")
            self.assertEqual(node["base"],first["number"])
            self.assertTrue(0<len(node["measurements"])<=12)

    def test_real_intervention_before_public_stop(self):
        o,ds = material(218,"q1","b",None)
        data,_ = lab.LabIntegration().produce("basereapplyb",[selected(ds)["text"]],o)
        node, = [n["value"] for n in data["trial_graph"]["nodes"].values()
                 if n["kind"]=="scope-test"]
        c = node["challenge"]
        self.assertEqual(len(c["altered"]),1+len(c["xs"]))
        self.assertNotEqual(c["observed"],c["original"])
        self.assertEqual(c["proposal"],c["original"])
        self.assertTrue(c["conflict"])

    def test_ambiguity_redirects_without_inventing_evidence(self):
        from study_reapply219 import investigate
        o,ds = material(218,"q1","a",None)
        d = selected(ds)
        record = investigate(o,d)
        self.assertFalse(record["variants"])
        observed = iter(record["observations"])
        def measure(*args,**kwargs):
            return next(observed),"ref"
        target = record["proposal"]["provider"]
        result = scoped.try_scope(o,d,record["prior"],lambda *args:None,measure,
                                  lambda *a,**kw:self.fail("ambiguous proposal"))
        self.assertEqual(result,(False,target))

    def test_no_synthetic_label_or_single_positive_rule(self):
        self.assertIsNone(scoped.occurrence([dict(xs=[2,2],history=[1,1],needed=[1])]))
        self.assertIsNone(scoped.cuts([dict(xs=[1,2],history=[1,0])],abs,int))
        self.assertEqual(list(scoped.coordinates("x % user")),[])
        self.assertEqual(list(scoped.coordinates("x // 0")),[])
        self.assertEqual(len(list(scoped.coordinates("x%2+x%3+x%5"))),4)
        # Raw window presence suffices. No evidence of a useful calculation.
        self.assertIsNone(scoped.reduction([dict(xs=[11,21],history=[0,1])],
                          [[0,[1]]],lambda x:x%10,lambda x:x//10,2,0))

    def test_linked_or_retained_result_is_not_refuted(self):
        o,ds = material(218,"q1","b",None)
        d = selected(ds)
        job = scoped.source(o,d)
        name = job["target"]
        d["trace"]["calls"][name]["uses"] = [job["provider"]]
        self.assertIsNone(scoped.vary(job,d,{},{},"",lambda *args:self.fail("linked")))

    def test_unavailable_measurement_prevents_substitution(self):
        o,ds = material(218,"q1","b",None)
        d = selected(ds)
        job = scoped.source(o,d)
        result,proposal = scoped.decide(o,d,job,lambda *a:None)
        self.assertIsNone(proposal)
        self.assertEqual(result["choice"],"hold")
