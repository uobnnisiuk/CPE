"""Post-audit E42 diagnostics. No replay candidate is a delivery or a new model trial.

Compare each observed repair with its original ordering and with selecting
every available action in menu order. This does not estimate what a model
would have chosen with a different prompt or different feedback.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from cpe.playbook.causal import sequence
from grade_playbook import evaluate, pin


def passes(order, slots):
    if type(slots) is not dict or "prep" not in slots:
        return False
    return evaluate(order, dict(contract="policy/1", order=pin(order), prep=slots["prep"],
                                branches={k: v for k, v in slots.items() if k != "prep"}))


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def trials(order, events):
    rows = []
    for event in events:
        row = event["details"]
        if event["event"] == "Tool" and row["device"] == "causal-probe/1":
            menus = row["result"]["menus"]
            baseline = sequence(order, menus)
            trial = dict(calls=[], raw_pass=None, ordered_pass=None, visited=None, reordered=None,
                         selected_all=None,
                         menu_sizes={k: len(v) for k, v in menus.items()},
                         all_pass=passes(order, baseline["proposed"]), all_visited=baseline["visited"])
            rows.append(trial)
        elif rows and event["event"] == "Inference":
            trial["calls"].append(dict(number=row["number"], state=row["state"]))
            if row["state"] == "ok":
                try:
                    proposal = json.loads(row["response"]["text"], object_pairs_hook=unique)
                except (ValueError, RecursionError):
                    proposal = None
                if (type(proposal) is dict and proposal.keys() == menus.keys()
                        and all(type(v) is list and all(type(s) is str for s in v)
                                for v in proposal.values())):
                    trial["raw_pass"] = passes(order, proposal)
                    trial["selected_all"] = all(sorted(proposal[k]) == sorted(v)
                                                 for k, v in menus.items())
        elif event["event"] == "Tool" and row["device"] == "permutation/1":
            ordered = row["result"]["proposed"]
            if not rows or trial["raw_pass"] is None or trial["ordered_pass"] is not None:
                raise ValueError("unpaired permutation")
            trial.update(ordered_pass=passes(order, ordered), visited=row["result"]["visited"],
                         reordered=ordered != proposal)
    return rows


def read_arm(root, mode, arm):
    blob = (root / (mode + ".zip")).read_bytes()
    if sha256(blob).hexdigest() != arm["archive"]:
        raise ValueError("archive changed")
    result = {}
    with ZipFile(BytesIO(blob)) as z:
        for key in arm["orders"]:
            order = json.loads(z.read(key + "/input.json"))
            events = list(map(json.loads, z.read(key + "/runs/job/events.jsonl").splitlines()))
            result[key] = order, events
    return result


def compare(left, right):
    def first(events):
        return next((e["details"] for e in events if e["event"] == "Inference"), None)

    a, b = first(left), first(right)
    if a is None or b is None:
        return None
    return dict(message=a["message"] == b["message"], seed=a["seed"] == b["seed"],
                text=(a["response"]["text"] == b["response"]["text"]
                      if a["state"] == b["state"] == "ok" else None))


def counts(rows):
    return dict(trials=len(rows), nominations=sum(r["raw_pass"] is not None for r in rows),
                scheduled=sum(r["ordered_pass"] is not None for r in rows),
                raw_pass=sum(r["raw_pass"] is True for r in rows),
                ordered_pass=sum(r["ordered_pass"] is True for r in rows),
                all_pass=sum(r["all_pass"] for r in rows),
                ordering_gain=sum(r["ordered_pass"] is True and not r["raw_pass"] for r in rows),
                ordering_loss=sum(r["ordered_pass"] is False and r["raw_pass"] for r in rows),
                selection_gain=sum(r["ordered_pass"] is True and not r["all_pass"] for r in rows),
                selection_loss=sum(r["ordered_pass"] is False and r["all_pass"] for r in rows))


def report(root):
    arms = json.loads((root / "summary.json").read_bytes())["arms"]
    comparison = read_arm(root, "agent", arms["agent"]) if "agent" in arms else None
    orders, all_rows = {}, []
    for key, (order, events) in read_arm(root, "causal", arms["causal"]).items():
        first_match = None
        if comparison is not None:
            other, baseline = comparison[key]
            if pin(order) != pin(other):
                raise ValueError("order mismatch")
            first_match = compare(events, baseline)
        rows = trials(order, events)
        all_rows.extend(rows)
        orders[key] = dict(accepted=arms["causal"]["orders"][key]["accepted"],
                           first_match=first_match, repairs=rows, counts=counts(rows))
    return dict(orders=orders, counts=counts(all_rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path, help="campaign directory after bench_playbook.py audit")
    print(json.dumps(report(cli.parse_args().archive), sort_keys=True, indent=2))
