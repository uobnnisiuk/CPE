"""Purely synthetic checks of the policy acceptance gate."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from cpe.playbook.inspector import inspect


def order():
    return dict(contract="playbook/1", request="Prepare one issue before deciding how to deliver it.",
                initial=["raw"], handoff=["draft", "pending"], budget=4,
                actions=[
                    dict(id="write", needs=["raw"], adds=["draft", "pending"], drops=["raw"], cost=1),
                    dict(id="sign", needs=["draft", "pending"], adds=["signed"], drops=["pending"], cost=1),
                    dict(id="send", needs=["signed", "online"], adds=["sent"], drops=["signed"], cost=2),
                    dict(id="file", needs=["signed", "offline"], adds=["stored"], drops=["signed"], cost=1)],
                cases=[
                    dict(id="web", signal=["online"], goal=["sent"], avoid=["pending", "signed"]),
                    dict(id="local", signal=["offline"], goal=["stored"], avoid=["pending", "signed"])])


def policy(source):
    raw = (json.dumps(source, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    return dict(contract="policy/1", order=sha256(raw).hexdigest(), prep=["write"],
                branches=dict(web=["sign", "send"], local=["sign", "file"]))


def change(obj, path, value):
    for k in path[:-1]:
        obj = obj[k]
    obj[path[-1]] = value


class PolicyAcceptance(unittest.TestCase):
    def reject(self, source, product, n=0):
        result = inspect(source, product)
        self.assertEqual((result["verdict"], result["checked"]), ("Fail", n))
        self.assertTrue(result["errors"])

    def test_independent_paths_costs_final_only_and_no_input_mutation(self):
        src = order()
        src["request"] += " 納品"
        plan = policy(src)
        saved = deepcopy((src, plan))
        # The common operation sign may be used in both mutually exclusive branches.
        self.assertEqual(inspect(src, plan), dict(verdict="Pass", checked=2, errors=[]))
        self.assertEqual((src, plan), saved)
        src["budget"] = 3
        self.reject(src, plan)  # stale even though structurally valid
        result = inspect(src, policy(src))
        self.assertEqual(result["checked"], 2)
        self.assertEqual(result["errors"], ["web: budget exceeded at send"])

    def test_signals_and_handoff_cannot_be_anticipated(self):
        src = order()
        src["actions"][0]["needs"].append("online")
        self.reject(src, policy(src))
        src = order()
        src["handoff"] = ["online"]
        self.reject(src, policy(src))
        src = order()
        src["handoff"] = ["raw"]  # dropped in prep
        self.reject(src, policy(src))
        src = order()
        plan = policy(src)
        plan.update(prep=[], branches=dict(web=["write", "sign", "send"], local=["write", "sign", "file"]))
        self.reject(src, plan)

    def test_case_id_is_observable_and_signals_do_not_leak(self):
        src = order()
        src["actions"][-1]["needs"].append("online")
        self.reject(src, policy(src), 2)
        for case in src["cases"]:
            case["signal"] = ["online", "offline"]
        self.assertEqual(inspect(src, policy(src))["verdict"], "Pass")
        src["cases"][-1]["goal"] = ["sent"]  # another case's success cannot satisfy this goal
        self.reject(src, policy(src), 2)

    def test_no_op_paths_still_require_a_valid_action_inventory(self):
        src = order()
        src["handoff"] = ["raw"]
        for case in src["cases"]:
            case.update(signal=[], goal=["raw"], avoid=[])
        src["cases"].append(dict(id="third", signal=[], goal=["raw"], avoid=[]))
        plan = policy(src)
        plan.update(prep=[], branches=dict(web=[], local=[], third=[]))
        self.assertEqual(inspect(src, plan), dict(verdict="Pass", checked=3, errors=[]))
        src["actions"] = []
        self.reject(src, dict(plan, order=policy(src)["order"]))

    def test_checks_negative_facts_cost_and_repeats_per_path(self):
        src = order()
        src["actions"][1]["drops"] = []
        result = inspect(src, policy(src))
        self.assertEqual((result["verdict"], len(result["errors"])), ("Fail", 2))
        src = order()
        src["actions"][0]["drops"] = []
        src["budget"] += 1
        for steps in (["write", "sign", "send"], ["sign", "sign", "send"],
                      ["send", "sign"], ["unknown"], []):
            plan = policy(src)
            plan["branches"]["web"] = steps
            self.reject(src, plan, 0 if len(set(steps)) < len(steps) else 2)

    def test_malformed_orders_do_not_pass_even_with_new_digest(self):
        for path, value in [
            (["budget"], True), (["actions", 0, "cost"], 1.0), (["actions", 1, "cost"], 0),
            (["actions", 0, "drops"], ["online"]), (["actions", 0, "adds"], ["raw"]),
            (["actions", 1, "id"], "prep"), (["actions", 1, "id"], "send"),
            (["cases", 0, "id"], "local"), (["cases", 0, "signal"], ["draft"]),
            (["cases", 1, "signal"], ["raw"]), (["initial"], ["raw", "raw"]),
            (["initial"], ["a"*19]), (["initial"], ["a\n"]), (["request"], "a"*351),
            (["request"], " "), (["request"], "control <|"),
            (["request"], "\t"), (["initial"], ["__x"]), (["cases", 1, "avoid"], "raw"),
            (["cases", 1, "goal"], [{}]), (["extra"], True), (["cases"], order()["cases"][:1]),
        ]:
            with self.subTest(path=path, value=value):
                src = order()
                change(src, path, value)
                self.reject(src, policy(src))

    def test_exact_coverage_and_fail_closed_on_bad_shapes(self):
        src = order()
        for path, value in [
            (["contract"], "policy/2"), (["order"], "0"*64), (["prep"], "write"),
            (["branches"], {"web": ["sign", "send"]}), (["branches", "other"], []),
            (["branches", "local"], [True]), (["branches", "web"], ["send"]*17),
            (["approved"], True), (["prep"], ["prep"]),
        ]:
            plan = policy(src)
            change(plan, path, value)
            self.reject(src, plan)
        loop = []
        loop.append(loop)
        for bad in (None, 1, b"{}", {}, loop, {"request": loop}):
            self.reject(bad, policy(src))
            self.reject(src, bad)
