"""Workload accounting uses journal snapshots, never a client's source store."""
from copy import deepcopy
import json
from unittest import TestCase

from cpe_front.effort import measure, panel_counts


VIEW = dict(order=dict(sources=[dict(id="s1", text="赤"), dict(id="s2", text="青空"),
                                dict(id="s3", text="黄緑色")]),
            fixed={"q1": dict(id="s1")}, offers=[["s1"], ["s2", "s3"], ["s2"]])


def client(*runs, feedback=()):
    return dict(id="secret-ticket", actor="secret-client", role="client", check=dict(kind="folio"),
                draft=dict(goal="secret-purpose"), runs=list(runs), feedback=list(feedback))


def prepared(**fields):
    return dict(seal="secret-seal", burden=panel_counts(VIEW), waiting_at=100.0,
                prepare_ns=5_000_000, effort=dict(calls=1, input_tokens=30, output_tokens=10),
                **fields)


def voted(**fields):
    return prepared(votes=[[False, True], [True]], reviewed_at=102.5,
                    receipt=dict(chosen=["s1", "s3", "s2"]), **fields)


class EffortTests(TestCase):
    def test_one_panel_with_repeated_text_and_inherited_candidate(self):
        self.assertEqual(panel_counts(VIEW), dict(questions=3, offers=4, checks=3,
                                                 reused=1, candidate_chars=8, source_chars=6))
        item = client(prepared())
        state = [item, dict(item, role="owner"), dict(item, check=dict(kind="software"))]
        original = deepcopy(state)
        report = measure(state)
        self.assertEqual(report, measure(state))
        self.assertEqual(state, original)
        self.assertEqual((report["runs"], report["panels"], report["pending"]), (1, 1, 1))
        self.assertEqual((report["offers"], report["votes"], report["human_sessions"]), (4, 0, 0))
        self.assertEqual(report["human_source_chars"], 0)
        self.assertIsNone(report["review_wait_ms"])
        self.assertIsNone(report["human_wait_ms"])

    def test_interrupted_attempts_keep_their_votes_and_preparation_cost_once(self):
        item = client(voted(result=dict(status="Blocked", reason="全体停止", calls=1, wall_ns=5_000_000)),
                      prepared(result=dict(status="Exhausted")),
                      prepared(result=dict(status="Cancelled")),
                      dict(stopped=True, result=dict(status="Blocked")))
        report = measure([item])
        self.assertEqual([report[k] for k in ("runs", "stopped", "expired", "cancelled", "blocked")],
                         [4, 2, 1, 1, 2])
        self.assertEqual([report[k] for k in ("calls", "tokens", "busy_ms")], [3, 120, 15])
        self.assertEqual([report[k] for k in ("panels", "offers", "reused", "checks")], [3, 12, 3, 9])
        self.assertEqual([report[k] for k in ("sessions", "votes", "negative_votes", "rejected")],
                         [1, 3, 1, 0])
        self.assertEqual((report["review_wait_ms"], report["human_wait_ms"]), (2500, 2500))

    def test_no_vote_attestation_veto_and_no_assignment(self):
        inherited = dict(seal="old", votes=[], receipt=dict(chosen=["s1"]),
                         result=dict(status="Delivered", reused=1))
        rejected = prepared(votes=[[False, False], [False]], receipt=dict(chosen=None),
                            reviewed_at=99.0, result=dict(status="Blocked"))
        veto = prepared(veto=True, reviewed_at=100.0, result=dict(status="Blocked"))
        report = measure([client(inherited, rejected, veto)])
        self.assertEqual([report[k] for k in ("sessions", "votes", "rejected", "vetoes")], [3, 3, 2, 1])
        self.assertEqual((report["panels"], report["measured_panels"], report["reused"]), (3, 2, 3))
        self.assertEqual((report["delivered"], report["accepted"]), (1, 0))
        self.assertEqual((report["timed_sessions"], report["review_wait_ms"]), (1, 0))

    def test_grouped_and_individual_decisions_have_distinct_denominators(self):
        batch = dict(pin="secret-batch", members=["secret-ticket", "secret-second"],
                     checks=4, negative=1, candidate_chars=10, source_chars=6, ready=101.0, at=102.5)
        shipped = dict(status="Delivered", tools=2, calls=1, input_tokens=30,
                       output_tokens=10, wall_ns=8_000_000)
        feedback = [dict(outcome="defect", fit=False, useful=True, note="secret-feedback"),
                    dict(outcome="accept", fit=True, useful=True)]
        state = [client(voted(batch=batch, result=shipped), voted(result=shipped), feedback=feedback),
                 dict(client(voted(batch=deepcopy(batch), result=dict(status="Cancelled"))),
                      id="secret-second")]
        report = measure(state)
        self.assertEqual(report, measure(reversed(state)))
        self.assertEqual([report[k] for k in ("sessions", "votes", "negative_votes", "group_count")],
                         [3, 9, 3, 1])
        self.assertEqual([report["human_"+k] for k in ("sessions", "votes", "negative",
                                                      "candidate_chars", "source_chars")],
                         [2, 7, 2, 18, 12])
        self.assertEqual((report["review_wait_ms"], report["human_wait_ms"]), (7500, 4000))
        self.assertEqual([report[k] for k in ("delivered", "accepted", "feedback", "defects", "fit", "useful")],
                         [2, 1, 2, 1, 1, 2])
        self.assertEqual((report["tools"], report["busy_ms"], report["tokens"]), (4, 21, 120))
        self.assertNotIn("secret", json.dumps(report, allow_nan=False))
