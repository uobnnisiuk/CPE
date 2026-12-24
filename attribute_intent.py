"""E43 diagnostics on sealed cohorts only. These counterfactuals cannot enter production."""
import argparse
from itertools import product
import json
from math import prod
from pathlib import Path
import time

from attribute_playbook import compare, passes, read_arm
from cpe.playbook import causal, intent


def fixed(order, board):
    fields = board["questions"]
    options = [q["options"] for q in fields.values()]
    costs = {a["id"]: a["cost"] for a in order["actions"]}

    def accepts(names):
        answer = dict(zip(fields, names, strict=True))
        linked = intent.link(order, board, answer)
        steps = intent.check(board, answer, linked)
        return passes(order, causal.sequence(order, steps)["proposed"])

    size = prod(map(len, options))
    return dict(combinations=size, feasible=(sum(map(accepts, product(*options))) if size <= 512 else None),
                first=accepts([v[0] for v in options]), last=accepts([v[-1] for v in options]),
                cheapest=accepts([min(v, key=costs.get) for v in options]))


def inspect(order, events):
    board = controls = None
    choices = None
    rows = []
    for event in events:
        d = event["details"]
        if event["event"] == "Inference" and board and d["state"] == "ok":
            choices = d["response"]["text"]
        if event["event"] != "Tool":
            continue
        if d["device"] == "means-board/1":
            if board is None:
                board = d["result"]
                controls = fixed(order, board)
            if board != d["result"]:
                raise ValueError("changed problem")
            choices = None
        elif d["device"] == "support-links/1":
            binding = json.loads(choices) if choices is not None else {}
            nominees = intent.check(board, binding, d["result"])
            links = d["result"]["trace"]
            used = [item for item in links if item["source"] == "nomination"]
            explicit = {k: [] for k in nominees}
            for item in used:
                names = explicit[item["slot"]]
                if item["action"] not in names:
                    names.append(item["action"])
            rows.append(dict(answers=binding, live_choices=len(used),
                             forced=sum(item["source"] == "unique" for item in links),
                             unresolved=sum(item["source"] == "unresolved" for item in links),
                             without_support=passes(order, causal.sequence(order, explicit)["proposed"]),
                             before_sort=passes(order, nominees), ordered=None))
        elif d["device"] == "permutation/1":
            if not rows or rows[-1]["ordered"] is not None:
                raise ValueError("unpaired scheduler")
            rows[-1]["ordered"] = passes(order, d["result"]["proposed"])
    return dict(controls=controls, repairs=rows)


def report(root):
    arms = json.loads((root/"summary.json").read_bytes())["arms"]
    agent = read_arm(root, "agent", arms["agent"]) if "agent" in arms else {}
    rows = {}
    for k, (order, events) in read_arm(root, "intent", arms["intent"]).items():
        result = inspect(order, events)
        if agent and order != agent[k][0]:
            raise ValueError("changed order")
        result["first_match"] = compare(agent[k][1], events) if agent else None
        receipt = arms["intent"]["orders"][k]
        result["accepted"] = receipt["accepted"]
        result["rescued_with_choices"] = bool(receipt["accepted"] and result["repairs"]
                                              and result["repairs"][-1]["live_choices"])
        rows[k] = result
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--timing", type=Path)
    args = cli.parse_args()
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    data = report(args.archive)
    if args.timing:
        timing = dict(elapsed_ns=time.monotonic_ns()-start, cpu_ns=time.process_time_ns()-cpu)
        with args.timing.open("x") as f:
            print(json.dumps(timing, sort_keys=True, indent=2), file=f)
    print(json.dumps(data, sort_keys=True, indent=2))
