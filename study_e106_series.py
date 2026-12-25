"""Verify the additional executable alternative against the archived paired prefixes."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from study_e104_series import comparison
from study_e105_series import compare, trace


def stages(costs):
    """Count physical runs once, including reused orders, not archived control references."""
    summary = {}
    aggregate = Counter()
    for n in range(100, 107):
        root = Path("records") / f"e{n}"
        orders = decode(read(root / "comparison.json"))["orders"]
        curve = decode(read(root / "curve.json"))["arms"]
        cells = {(mode, key) for key, row in orders.items() for mode in row}
        require(cells == {(mode, key) for mode, row in curve.items() for key in row},
                "unequal population")
        row = Counter()
        peak = 0
        for mode, key in sorted(cells):
            run = orders[key][mode]
            trials = curve[mode][key]["trials"]
            require(run["first"] == trials[0]["passed"] and
                    run["current"] == trials[-1]["selected_pass"], "acceptance mismatch")
            row.update(runs=1, drafts=len(trials), qualified=sum(t["passed"] for t in trials),
                       shipped=int(run["delivered"]), initial=int(run["first"]))
            peak = max(peak, run["used"]["context"])
            row.update({field: run["resources"][field] for field in costs})
        aggregate.update(row)
        summary[root.name] = dict(row, peak_context=peak)
    require(all(aggregate[k] == v for k, v in costs.items()), "double counted follow-up")
    return summary


def complete():
    history = compare()
    require(history==decode(read(Path("records/e105/series.json"))),"changed prior results")
    costs = Counter(history["all_runs"])
    root, ref = Path("examples/e106"),Path("examples/e105")
    orders = decode(read(root/"manifest.json"))["orders"]
    require(orders==decode(read(ref/"manifest.json"))["orders"] and
            read(root/"criteria.json")==read(ref/"criteria.json"),"different conditions")
    for spec in orders:
        key, pin = spec["key"],spec["sha256"]
        control, _, _ = comparison("e103",key,pin,"fork")
        base_calls, base_drafts, _ = trace("e103",key,"fork")
        mode = "parallelview"
        match,row,resources = comparison("e106",key,pin,mode)
        require(control==match,"changed setup or first draft")
        calls,drafts,evidence = trace("e106",key,mode)
        row.update(same_inference_prefix=base_calls==calls[:len(base_calls)],
                   same_public_prefix=base_drafts==drafts[:len(base_drafts)],
                   shared_calls=len(base_calls),shared_drafts=len(base_drafts),
                   observation=version(evidence["measure"]) if "measure" in evidence else None,
                   target=(evidence.get("alternate") or {}).get("target"),
                   choice=evidence.get("comparison"))
        trial = history["follow_up"][key]
        trial["arms"].append(row)
        trial["identical_observation"] = bool(trial["identical_observation"] and
                                              row["observation"]==trial["arms"][1]["observation"])
        for field in list(costs):
            costs[field]+=resources[field]
    history["stages"] = stages(costs)
    history["all_runs"]=costs
    return history


if __name__=="__main__":
    sys.stdout.buffer.write(encode(complete()))
