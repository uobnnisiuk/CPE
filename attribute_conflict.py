"""After replay and grading, compare matched attempts and alternative local edits offline."""
import argparse
from itertools import product
import json
from math import prod
from pathlib import Path
import time

from attribute_playbook import passes, read_arm
from cpe.playbook import causal, conflict


def paired(left, right, event, field):
    def collect(events):
        return [field(row["details"]) for row in events if row["event"] == event][:2]
    a, b = collect(left), collect(right)
    return dict(same=a == b, compared=min(len(a), len(b)))


def counterfactual(order, prior, alert, edit):
    """Keep unaffected phases as executed. All branches still face the external grader."""
    selected = conflict.apply(prior, alert, edit)
    plan = causal.sequence(order, selected)["proposed"]
    updated = {k: plan[k] if k in edit else v for k, v in prior["proposed"].items()}
    return passes(order, updated)


def analyze(order, events):
    alert = None
    response = None
    attempt = -1
    for row in events:
        d = row["details"]
        if row["event"] == "Progress":
            attempt += 1
        if row["event"] == "Tool" and d["device"] == "resource-conflict/1":
            alert = d["result"]
            before = attempt
        if row["event"] == "Inference" and d["node"] == "edit" and d["state"] == "ok":
            response = json.loads(d["response"]["text"])
    if not alert or not alert["alerts"]:
        return dict(edit_trigger=False, diagnosed=alert is not None)
    states = [e["details"]["observations"] for e in events if e["event"] == "Progress"][before]
    model = [e["details"]["result"]["proposed"] for e in events
             if e["event"] == "Tool" and e["details"]["device"] == "permutation/1"][0]
    prior = dict(proposed=model,
                 states={k: "Rejected" if v["defect"] else "Accepted" for k, v in states.items()})
    fields = conflict.edits(prior, alert)
    count = prod(map(len, fields.values()))

    def accepts(values):
        return counterfactual(order, prior, alert, dict(zip(fields, values, strict=True)))

    return dict(edit_trigger=True, diagnosed=True, response=response, alerts=alert["alerts"],
                options=fields, combinations=count,
                feasible=sum(map(accepts, product(*fields.values()))) if count <= 256 else None,
                first=accepts([v[0] for v in fields.values()]), last=accepts([v[-1] for v in fields.values()]),
                chosen=(counterfactual(order, prior, alert, response) if response else None))


def records(root, name):
    data = json.loads((root/"summary.json").read_bytes())["arms"][name]
    return read_arm(root, name, data), data["orders"]


def report(root, reference):
    alternatives, scores = records(root, "conflict")
    index = {}
    for other in reference or [root]:
        raw, baseline = records(other, "intent")
        for key, (order, events) in raw.items():
            if key in index:
                raise ValueError("ambiguous baseline")
            index[key] = (order, events, baseline[key])
    rows = {}
    for key, (order, events) in alternatives.items():
        original, old, score = index[key]
        if original != order:
            raise ValueError("different orders")
        observation = analyze(order, events)
        pair = paired(old, events, "Inference", lambda d: (d["message"], d["seed"], d.get("response")))
        progress = paired(old, events, "Progress", lambda d: d["observations"])
        rows[key] = dict(accepted=scores[key]["accepted"], baseline=score["accepted"],
                         inference=pair, progress=progress, **observation)
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("reference", nargs="*", type=Path)
    cli.add_argument("--timing", type=Path)
    args = cli.parse_args()
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    data = report(args.archive, args.reference)
    if args.timing:
        timing = dict(elapsed_ns=time.monotonic_ns()-start, cpu_ns=time.process_time_ns()-cpu)
        with args.timing.open("x") as f:
            print(json.dumps(timing, sort_keys=True, indent=2), file=f)
    print(json.dumps(data, sort_keys=True, indent=2))
