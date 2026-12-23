"""E8 final comparison. Read sealed bytes and offline scores, never execute candidates.

Cells are counted over successive locally tested proposals. For a guided revision
also report changes relative to the selected basis, which can be older. The
standalone bench's sealed ZIP counts as a submission, never as a shipment.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from grade_e8 import PUBLIC, PUBLIC_HASHES, PINS
from results_e6 import digest, evidence, ledgers, ratio, require, version
from results_e7 import delta, observations, rates


ARMS = ("standard", "external", "integrated")
TASKS = tuple(PUBLIC_HASHES)


def trace(events, api, arm, meta, stats):
    """Count policies by tested candidate, separately from driver-specific commands."""
    calls, tests, actions, cells, changes = [], [], [], [], []
    decisions = {}
    strategy = "initial"
    stats.update(delta({}, {}))
    stats.update(samples=0, feedback=0, guides=0, identical=0, repeated=0, unchanged_basis=0)
    for event in events:
        kind, d = event["event"], event["details"]
        if kind == "Inference":
            calls.append(d)
        elif kind == "Repair":
            strategy = d["strategy"]
        elif kind == "Tested":
            tests.append(d)
            if d["node"] == "qa":
                continue
            i = len(cells)
            require(i < 3 and d["node"] == api["name"], meta["task"])
            values = observations(d["result"], api)
            if i:
                # The standalone library does not emit Repair for fresh rollouts.
                if arm == "external" and strategy is None:
                    strategy = "sample"
                require(strategy, "missing strategy")
                basis = i
                if strategy == "guide":
                    basis = decisions["Selection"]["winner"]
                    require(1 <= basis <= i, "missing selected candidate")
                prior = [t["target"] for t in tests[:-1] if t["node"] != "qa"]
                difference = delta(cells[-1], values)
                stats.update(difference)
                stats.update(samples=strategy == "sample", feedback=strategy != "sample",
                             guides=strategy == "guide", identical=d["target"] == prior[-1],
                             repeated=d["target"] in prior, unchanged_basis=d["target"] == prior[basis-1])
                changes.append(dict(trial=i+1, strategy=strategy, previous=difference,
                                    basis=basis, from_basis=delta(cells[basis-1], values),
                                    unchanged_basis=d["target"] == prior[basis-1]))
            cells.append(values)
            actions.append(strategy)
            strategy = None
        elif kind in ("Selection", "FinalChoice"):
            rewards = d["rewards"]
            require(kind not in decisions and len(rewards) == len(cells) and rewards and
                    d["winner"] == rewards.index(max(rewards))+1, "unbound selection")
            decisions[kind] = d
    local = [d for d in tests if d["node"] != "qa"]
    require(meta["calls"] == len(calls) <= 6 and meta["tools"] == len(tests) <= 10
            and meta["inference_ns"] == sum(c["elapsed_ns"] for c in calls)
            and meta["test_ns"] == sum(t["elapsed_ns"] for t in tests), "usage")
    require(all(c["seed"] == 71+i for i, c in enumerate(calls)), "seed sequence")
    choice = decisions.get("FinalChoice")
    if arm == "standard":
        require(not decisions, "unexpected selector")
    elif stats["submitted"]:
        require(choice and "Selection" in decisions, "submission missing selection")
    winner = choice["winner"] if choice else len(local)
    if stats["submitted"]:
        require(local and local[winner-1]["result"]["verdict"] == "Pass"
                and tests[-1]["node"] == "qa" and tests[-1]["result"]["verdict"] == "Pass"
                and local[winner-1]["target"] == tests[-1]["target"], "submission gate")
    stats.update(tested_candidates=len(local), additional=len(changes), attempted=bool(changes),
                 orders_with_feedback=stats["feedback"] > 0, orders_with_samples=stats["samples"] > 0,
                 qa_tests=len(tests)-len(local), selection=int(bool(choice)),
                 selected_earlier=int(bool(choice) and winner < len(local)),
                 selected_later=int(bool(choice) and winner > 1),
                 local_inconclusive=any(t["result"]["verdict"] == "Inconclusive" for t in tests))
    if stats["rescued"]:
        require(winner > 1, "rescue without a new candidate")
    stats.update(rescued_sample=stats["rescued"] and actions[winner-1] == "sample",
                 rescued_feedback=stats["rescued"] and actions[winner-1] != "sample")
    signals = dict(
        instruction=[version([c["message"], c.get("maximum"), c["device"]]) for c in calls],
        seed=[c["seed"] for c in calls],
        response=[version([c["state"], c.get("response")]) for c in calls],
        output=[t["target"] for t in local],
        inspection=[version([t["node"], t["cases"], t["target"], t["result"]]) for t in tests],
        selection=decisions,
    )
    return signals, actions, changes


def measure(arm, task, timing, grade, files):
    name = arm+"-"+task
    meta = json.loads(files["summary.json"])
    row = dict(meta, run=name, elapsed_ns=timing["elapsed_ns"],
               delivery=digest(files["delivery.zip"]) if "delivery.zip" in files else None)
    manifest, events = evidence(files, row, grade)
    external = arm == "external"
    public = (PUBLIC/(task+".json")).read_bytes()
    require(name == timing["run"] and task == meta["task"] and meta["seed"] == 71
            and meta["attachment"] == PUBLIC_HASHES[task] == digest(public)
            and meta.get("measurement_only", False) is external, name)
    submitted = grade["delivered"]
    shipped = submitted and not external
    require(("permit.json" in manifest) == shipped and
            any(e["event"] == "Delivered" for e in events) == shipped, name)
    stats = Counter({k: row[k] for k in ("calls", "input_tokens", "output_tokens", "tools",
                     "inference_ns", "test_ns", "elapsed_ns", "recoveries", "intervention")})
    first, good = grade["first"], grade["accepted"]
    stats.update(n=1, first=first, initial_failed=not first, initial_missing="first.py" not in files,
                 submitted=submitted, accepted=good, final_failed=not good, rescued=good and not first,
                 delivered=shipped, escaped=shipped and grade["false_accept"],
                 failed_submissions=grade["false_accept"], inconclusive=grade["inconclusive"],
                 tokens=row["input_tokens"]+row["output_tokens"], grading_ns=grade["elapsed_ns"],
                 control_ns=row["elapsed_ns"]-row["inference_ns"]-row["test_ns"])
    require(0 < row["elapsed_ns"] and stats["control_ns"] >= 0 and stats["tokens"] <= 10000
            and stats["output_tokens"] <= 1800 and row["plan_calls"] == 0, name)
    for k in ("elapsed_ns", "calls", "tokens"):
        stats["unsuccessful_"+k] = 0 if good else stats[k]
    signals, actions, changes = trace(events, json.loads(public)["interface"], arm, meta, stats)
    return dict(run=name, task=task, measurement_only=external,
                status="Submitted" if submitted and external else meta["status"],
                reason=meta["reason"], metrics=dict(stats), actions=actions, changes=changes,
                signals=signals, first_module=manifest.get("first.py"),
                package=manifest.get("delivery.zip"), profile=meta["profile"],
                grade={k: grade[k] for k in ("first_public", "first_private", "public", "private")})


def summarize(rows):
    total = Counter()
    for row in rows:
        total.update(row["metrics"])
    summary = {k[:-3]+"_s" if k.endswith("_ns") else k:
               round(v/1e9, 6) if k.endswith("_ns") else v for k, v in total.items()}
    summary.update(rates(total), first_rate=ratio(total["first"], total["n"]),
                   final_rate=ratio(total["accepted"], total["n"]),
                   rescue_rate=ratio(total["rescued"], total["initial_failed"]),
                   escape_rate=ratio(total["escaped"], total["delivered"]),
                   identical_rate=ratio(total["identical"], total["additional"]),
                   repeated_rate=ratio(total["repeated"], total["additional"]),
                   stops=dict(Counter(r["reason"] for r in rows if r["reason"])))
    return summary, total


def compare(runs, totals):
    std, ext, cpe = ([runs[a+"-"+task] for task in TASKS] for a in ARMS)
    keys = ext[0]["signals"].keys()
    # Empty lists or two missing decisions are not evidence of agreement.
    matches = {}
    for a, b in zip(ext, cpe):
        x, y = a["signals"], b["signals"]
        same = {k: bool(x[k]) and x[k] == y[k] for k in keys}
        same["selection"] &= "FinalChoice" in x["selection"] and "Selection" in x["selection"]
        same["grade"] = a["grade"] == b["grade"]
        matches[a["task"]] = same
    agreement = dict(n=len(TASKS), by_task=matches,
                     same={k: sum(m[k] for m in matches.values()) for k in matches[TASKS[0]]})
    old, standalone, new = (totals[a] for a in ARMS)
    both = [(a, b) for a, b in zip(std, cpe)
            if not a["metrics"]["first"] and not b["metrics"]["first"]]
    rescued = {arm: sum(pair[i]["metrics"]["rescued"] for pair in both)
               for i, arm in enumerate(("standard", "integrated"))}
    lost = [a["task"] for a, b in zip(std, cpe) if a["metrics"]["accepted"] and not b["metrics"]["accepted"]]
    checks = dict(speed=new["accepted"] > 0 and
                  100*new["accepted"]*old["elapsed_ns"] >= 105*old["accepted"]*new["elapsed_ns"],
                  vs_standard=new["accepted"] >= old["accepted"], no_loss=not lost,
                  no_escape=not new["escaped"], conclusive=not (new["inconclusive"] or new["local_inconclusive"]),
                  more_rescues=rescued["integrated"] > rescued["standard"],
                  vs_external=new["accepted"] >= standalone["accepted"],
                  generation_and_selection=all(agreement["same"][k] == len(TASKS)
                                               for k in ("instruction", "seed", "selection")))
    criteria = dict(both_initially_failed=len(both), rescued_common=rescued, lost=lost,
                    checks=checks, numeric_pass=all(checks.values()), governance_and_regression="separate")
    return agreement, criteria


def results(root):
    runs, summary, totals = {}, {}, {}
    for arm in ARMS:
        folder = Path(root)/arm
        times = [json.loads(line) for line in (folder/"timing.jsonl").read_bytes().splitlines()]
        grades = json.loads((folder/"grade.json").read_bytes())
        files = ledgers(folder)
        names = [arm+"-"+t for t in TASKS]
        require([t["run"] for t in times] == names and set(names) == grades.keys() == files.keys()
                and version({g["task"]: g["private_hash"] for g in grades.values()}) == PINS, arm)
        rows = [measure(arm, task, t, grades[name], files[name]) for task, name, t in zip(TASKS, names, times)]
        runs.update({r["run"]: r for r in rows})
        summary[arm], totals[arm] = summarize(rows)
    require(len({r["profile"] for r in runs.values()}) == 1, "different model profiles")
    agreement, criteria = compare(runs, totals)
    return dict(summary=summary, runs=runs, agreement=agreement, criteria=criteria)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(results(parser.parse_args().root), sort_keys=True, indent=2))
