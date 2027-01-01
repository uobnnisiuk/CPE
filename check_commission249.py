"""Synthetic commissioning and ledger replay. No model, archive or exam.

PYTHONPATH=tests:. python3 -B check_commission249.py
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import test_e107 as lab
from test_assignment248 import task
from test_construct import events
from cpe.plant import decode, encode, read, version
from cpe.studio import branching, runtime
from cpe.studio.comparison import Comparison
from cross_brief247 import request
from study_assignment249 import trace
from study_production234 import profile


RULE = "Do not use sets. Use deterministic operations only.\n"
FRONT = "Assigned output (order data): Give twice the count.\n"
FIX = "    return 2*size(xs)"
REPEAT = "    return size(xs)"


def text_order():
    order = task()
    order["request"] = "Count the supplied words and give twice their count."
    for api in order["api"]:
        api["tests"][0]["args"] = [["lime", "lime"]]
    return order


def messages(order, prefix=RULE):
    whole = branching.instructions(order)
    local = request(order, "twice")
    return (dict(whole, text=prefix+whole["text"]),
            dict(local, text=prefix+local["text"]))


def slots(order, mode, stats, book, calls):
    # Reuse the production slot parser with no scores from independent tests.
    drafts = book["attempts"]
    row = dict(resources=stats, selected=drafts[-1]["selected"],
               calls=[dict(state=c["state"], seed=c["seed"], node=c["node"]) for c in calls],
               trials=[dict(step=d["number"], selected=d["selected"], calls=d["calls"],
                            route=d["plan"]["route"], public_passed=len(d["trace"]["passed"]),
                            unobserved=sum(c["result"] == "unobserved"
                                           for c in d["trace"]["conditions"])) for d in drafts])
    scores = dict(trials=[dict(draft=d["number"], selected=d["selected"], base=d["base"],
                               passed=None) for d in drafts])
    return profile(order, book, calls, row, scores, runtime.allocation(mode))


class Commission(unittest.TestCase):
    def replay(self, order, mode, replies, expected):
        raw = encode(order)
        device = runtime.adapter(mode)
        scripted = iter(replies)

        def respond(message, limit, seed, timeout):
            reply = next(scripted)
            if isinstance(reply, Exception):
                raise reply
            return dict(text=reply, input=120, output=20, seed=seed,
                        prompt=version(device.prompt(message)), limit=False)

        with TemporaryDirectory() as tmp, \
                patch.object(Comparison, "__enter__", return_value=device), \
                patch.object(Comparison, "__exit__", return_value=False), \
                patch.object(device, "count", return_value=120), \
                patch.object(device, "generate", side_effect=respond) as generated:
            root = Path(tmp)/"cell"
            stats = runtime.produce(root, raw, mode)
            self.assertEqual(stats, runtime.verify(root, raw, mode))
            self.assertEqual(generated.call_count, len(replies))
            self.assertEqual(stats["status"], "Review")
            path = root/"runs"/"job"
            self.assertEqual(read(root/"input.json"), raw)
            self.assertEqual(decode(read(path/"g1.json"))["order"], order)
            self.assertEqual(decode(read(path/"evidence.json"))["result"]["verdict"], "Pass")
            self.assertFalse((path/"permit.json").exists())
            book = decode(read(path/"g3.json"))["material"]
            calls = [e["details"] for e in map(decode, read(path/"events.jsonl").splitlines())
                     if e["event"] == "Inference"]
        self.assertEqual([c["message"] for c in calls], expected)
        self.assertEqual([c["node"] for c in calls], ["draft"]+["retry"]*(len(calls)-1))
        self.assertEqual([c["maximum"] for c in calls], [1600]*len(calls))
        seed = 83 if mode.endswith("b") else 71
        self.assertEqual([c["seed"] for c in calls], list(range(seed, seed+len(calls))))
        return book, calls, slots(order, mode, stats, book, calls)

    def test_both_seeds_whole_local_retry_and_restart(self):
        order = text_order()
        whole, local = messages(order)
        front = dict(local, text=FRONT+local["text"])
        for suffix in "ab":
            self.replay(order, "basealone"+suffix, [lab.BAD, lab.GOOD], [whole, whole])
            control = None
            for style in ("reclaim", "unit", "briefing"):
                with self.subTest(style=style, suffix=suffix):
                    enabled = style == "briefing"
                    book, calls, row = self.replay(order, "base"+style+suffix,
                        [lab.BAD, REPEAT, REPEAT, lab.GOOD],
                        [whole, front if enabled else local, local, whole])
                    if style == "reclaim":
                        control = row["slots"]
                    self.assertEqual(len(events(book, "assignment")), int(enabled))
                    audits = trace(order, book, calls, row, control, enabled)
                    self.assertEqual([r["applied"] for r in audits], [enabled, False])
                    self.assertTrue(all(r["matched"] and r["others_preserved"] for r in audits))
                    if enabled:
                        fault = list(control)
                        fault[1] = dict(control[1], state="fault", reply=None)
                        lost = trace(order, book, calls, row, fault, enabled)[0]
                        self.assertFalse(lost["matched"])
                        self.assertIsNone(lost["same_reply"])

    def test_first_local_after_restart_and_transport_retry(self):
        order = text_order()
        whole, local = messages(order)
        front = dict(local, text=FRONT+local["text"])
        book, calls, row = self.replay(order, "basebriefingb",
            ["not python", lab.BAD, OSError("synthetic disconnect"), FIX],
            [whole, whole, front, front])
        marker, = events(book, "assignment")
        self.assertEqual((marker["slot"], marker["plain"], marker["message"]),
                         (3, version(local), version(front)))
        audit, = trace(order, book, calls, row, [], True)
        self.assertEqual((audit["slot"], audit["applied"], audit["others_preserved"]),
                         (4, True, True))

    def test_unsuffixed_unit_and_legacy_keep_original_prompts(self):
        order = text_order()
        whole, local = messages(order, "")
        for mode in ("baseunit", "baselegacya"):
            with self.subTest(mode=mode):
                book, _, _ = self.replay(order, mode, [lab.BAD, FIX], [whole, local])
                self.assertFalse(events(book, "assignment"))

    def test_request_does_not_change_the_accepted_python_subset(self):
        order = text_order()
        whole, _ = messages(order)
        # An empty/nonempty test does not depend on set iteration order.
        body = lab.GOOD.replace("return len(xs)", "return len(xs) if set(xs) else 0")
        book, _, _ = self.replay(order, "basebriefinga", [body], [whole])
        self.assertEqual(book["current"], body+"\n")
        self.assertFalse(events(book, "assignment"))

    def test_only_public_string_inputs_trigger_the_rule(self):
        order = text_order()
        for api in order["api"]:
            api["tests"] = [dict(args=[[]], expected=0)]
        whole, local = messages(order, "")
        self.replay(order, "basereclaima", [lab.BAD.replace("1*", "1+"), FIX], [whole, local])
        order["api"][-1]["tests"].append(dict(args=[[""]], expected=2))
        whole, local = messages(order)
        self.replay(order, "baseunitb", [lab.BAD, FIX], [whole, local])


if __name__ == "__main__":
    unittest.main()
