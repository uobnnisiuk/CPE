"""Aggregate E7 sealed public ledgers and independent grades. Never load candidates.

Per-run times are in ns, summary times in seconds. A cell is one (public case,
output key) at one generation stage. A repair pair spans consecutive generations
of the same stage, including generations that never reached a working test.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from grade_e7 import PINS, PUBLIC
from results_e6 import activity, digest, evidence, ledgers, matched, ratio, require, summarize, version


ROUTES = dict(standard="single", field="single", edit="single",
              serial="partition", networkx="partition")
PAIRS = (("standard", "field"), ("standard", "edit"), ("serial", "networkx"))
TASKS = ("tango", "umber", "violet", "willow")


def observations(result, spec):
    """Do not infer cell successes from case counts or missing failures."""
    cases = spec["tests"]
    count = result["checked"]
    require(type(count) is int and 0 <= count <= len(cases)
            and result["verdict"] in ("Pass", "Fail", "Inconclusive"), spec["name"])
    if result["verdict"] == "Pass":
        require(count == len(cases) and result["errors"] == [] and "cells" not in result, spec["name"])
        return {(i, key): True for i, case in enumerate(cases, 1) for key in case["expected"]}
    values = {}
    for cell in result.get("cells", []):
        i, key = cell["case"], cell["key"]
        require(result["verdict"] == "Fail" and type(i) is int and 1 <= i <= count
                and key in cases[i-1]["expected"] and (i, key) not in values
                and type(cell["pass"]) is bool and type(cell["actual"]) is str, spec["name"])
        values[i, key] = cell["pass"]
    return values


def delta(before, after):
    passed = {k for k in before if before[k]}
    failed = before.keys() - passed
    now = {k for k in after if after[k]}
    lost = before.keys() - after.keys()
    return dict(prior_pass=len(passed), kept=len(passed & now),
                regressed=len(passed & (after.keys() - now)), unobserved=len(passed & lost),
                prior_fail=len(failed), recovered=len(failed & now),
                still_failed=len(failed & (after.keys() - now)), failed_unobserved=len(failed & lost),
                newly_observed=len(after.keys() - before.keys()))


def rates(t):
    return dict(kept_rate=ratio(t["kept"], t["prior_pass"]),
                regression_rate=ratio(t["regressed"], t["prior_pass"]),
                unobserved_rate=ratio(t["unobserved"], t["prior_pass"]),
                recovery_rate=ratio(t["recovered"], t["prior_fail"]),
                good_per_hour=ratio(3600 * 10**9 * t["accepted"], t["elapsed_ns"]))


def transitions(events, specs, stats, arm):
    """Bind tests to local candidates. Exclude independent QA and repeated Defect events."""
    attempts = {n: [] for n in specs}
    stats.update(edits_applied=0, edits_rejected=0)
    for event in events:
        d = event["details"]
        node = d.get("node")
        if event["event"] == "Generated":
            edit = d.get("edit", "none")
            require(node in specs and d["trial"] == len(attempts[node]) + 1 and
                    (edit == "none" or (arm == "edit" and d["trial"] > 1
                                        and edit in ("applied", "rejected"))), event["run"])
            stats["edits_applied"] += edit == "applied"
            stats["edits_rejected"] += edit == "rejected"
            attempts[node].append(dict(target=d["candidate"], edit=edit, verdict="NotRun", cells={}))
        elif event["event"] == "Tested" and node != "qa":
            trial = attempts[node][-1]
            require(trial["verdict"] == "NotRun" and trial["target"] == d["target"]
                    and d["cases"] == version([specs[node]]), event["run"])
            trial.update(verdict=d["result"]["verdict"], cells=observations(d["result"], specs[node]))
    changes = []
    counts = Counter(delta({}, {}))
    for node, trials in attempts.items():
        for i, (prev, trial) in enumerate(zip(trials, trials[1:]), 2):
            require(prev["verdict"] == "Fail", node)
            diff = delta(prev["cells"], trial["cells"])
            counts.update(diff)
            changes.append(dict(node=node, trial=i, edit=trial["edit"], verdict=trial["verdict"], **diff))
    require(len(changes) == stats["repairs"], arm)
    stats.update(**counts, pairs_with_prior_pass=sum(c["prior_pass"] > 0 for c in changes),
                 orders_with_prior_pass=counts["prior_pass"] > 0,
                 pairs_with_regression=sum(c["regressed"] > 0 for c in changes),
                 pairs_with_unobserved=sum(c["unobserved"] > 0 for c in changes))
    return changes


def measure(arm, row, grade, files):
    run = row["run"]
    manifest, events = evidence(files, row, grade)
    installed, = [e["details"]["record"] for e in events if e["event"] == "PluginSet"]
    expected = dict(harness="aider" if arm == "edit" else "whole",
                    optimizer="field" if arm == "field" else "standard",
                    graph="networkx" if arm == "networkx" else "serial")
    require({k: v["id"] for k, v in installed["slots"].items()} == expected, run)
    plan = json.loads(files.get("g2.json", b"{}"))
    steps = plan.get("steps", {})
    owners = (plan.get("proposal") or {}).get("owners")
    specs = {}
    if plan:
        public, = json.loads(files["g1.json"])["functions"]
        specs = plan.get("parts", {public["name"]: public})
        require(plan["plugins"] == installed and plan["g1"] == manifest["g1.json"] and plan["route"] == ROUTES[arm]
                and "qa" in steps and bool(owners) == (ROUTES[arm] == "partition")
                and specs.keys() == {k for k, v in steps.items() if v["op"] == "generate"}
                and all(steps[n]["contract"] == version(s) for n, s in specs.items()), run)
    if owners:
        proposals = [e["details"]["response"]["text"] for e in events if e["event"] == "Inference"
                     and e["to"] == "L3" and e["details"]["state"] == "ok"]
        require(json.loads(proposals[-1]) == plan["proposal"] and
                len(set(owners.values())) == len(specs) >= 2, run)
    if "g3.json" in files:
        require(json.loads(files["g3.json"])["g2"] == manifest["g2.json"], run)

    stats = Counter({key: row[key] for key in ("calls", "input_tokens", "output_tokens", "tools",
                    "inference_ns", "test_ns", "elapsed_ns", "reused", "recoveries", "intervention")})
    initial, retention = activity(events, steps, row, stats)
    changes = transitions(events, specs, stats, arm)
    repairs = [e["details"] for e in events if e["event"] == "Repair"]
    first, good, attempted = grade["first"], grade["accepted"], stats["repairs"] > 0
    stats.update(n=1, approved=bool(plan), rejected=row["rejected"], generation_steps=len(specs),
                 first=first, initial_missing="first.py" not in files, initial_failed=not first,
                 attempted=attempted, repair_requested=stats["repair_commands"] > 0,
                 field_commands=sum(d.get("strategy") == "retain" for d in repairs),
                 earlier_basis=sum("basis" in d and d["basis"] != d["previous"] for d in repairs),
                 rescued=not first and attempted and good, accepted=good, final_failed=not good,
                 delivered=grade["delivered"], escaped=grade["false_accept"],
                 inconclusive=grade["inconclusive"], grading_ns=grade["elapsed_ns"],
                 delivery_inconclusive="Inconclusive" in (grade["public"], grade["private"]),
                 tokens=row["input_tokens"] + row["output_tokens"],
                 plan_tokens=stats["plan_input_tokens"] + stats["plan_output_tokens"],
                 repair_tokens=stats["repair_input_tokens"] + stats["repair_output_tokens"],
                 repair_ns=stats["repair_inference_ns"] + stats["repair_test_ns"],
                 non_inference_ns=row["elapsed_ns"] - row["inference_ns"],
                 control_ns=row["elapsed_ns"] - row["inference_ns"] - row["test_ns"])
    for k in ("elapsed_ns", "calls", "tokens", "repair_ns", "repair_tokens"):
        stats["unsuccessful_" + k] = 0 if good else stats[k]
    if "plan_ns" in row:
        stats["plan_ns"] = row["plan_ns"]
        require(stats["plan_inference_ns"] <= row["plan_ns"] <= row["elapsed_ns"], run)
    require(stats["control_ns"] >= 0 and row["elapsed_ns"] > 0, run)
    work = [e["details"]["node"] for e in events if e["event"] == "work"]
    judgments = [(e["details"]["node"], e["details"]["result"]["verdict"])
                 for e in events if e["event"] == "Tested"]
    graph = {k: v for k, v in plan.items() if k != "plugins"}
    return dict(run=run, task=row["task"], seed=row["seed"], status=row["status"], reason=row["reason"],
                owners=owners, g2=manifest.get("g2.json"), graph=version(graph) if plan else None,
                work=work, judgments=judgments, initial=initial, retention=retention, changes=changes,
                metrics=dict(stats), rates=rates(stats), first_module=manifest.get("first.py"),
                attachment=row["attachment"],
                grade={k: grade[k] for k in ("first_public", "first_private", "public", "private", "private_hash")})


def arm_results(path):
    settings = json.loads((path / "settings.json").read_bytes())
    rows = list(map(json.loads, (path / "timing.jsonl").read_bytes().splitlines()))
    grades = json.loads((path / "grade.json").read_bytes())
    runs = ledgers(path)
    require(settings["suite"] == "external" and settings["arm"] == path.name
            and settings["route"] == ROUTES[path.name]
            and tuple(r["task"] for r in rows) == TASKS
            and {r["run"] for r in rows} == grades.keys() == runs.keys()
            and version({g["task"]: g["private_hash"] for g in grades.values()}) == PINS, path)
    results = {}
    for row in rows:
        name, task = row["run"], row["task"]
        require(name == f"{path.name}-{task}-71" and row["seed"] == 71
                and row["profile"] == version(settings["profile"])
                and row["attachment"] == digest((PUBLIC / (task + ".json")).read_bytes()), name)
        results[task] = measure(path.name, row, grades[name], runs[name])
    summary, t = summarize(results.values())
    if "plan_ns" not in t:
        del summary["plan_fraction_elapsed"]
    summary.update(rates(t))
    return results, summary, settings


def comparison(data, control, candidate):
    left, right = data[control], data[candidate]
    pairs = {}
    for task in TASKS:
        x, y = left[task], right[task]
        pair = pairs[task] = matched(x, y)
        comparable = pair["shared_steps"] and not pair["control_only"] and not pair["candidate_only"]
        for key in ("message", "response", "output", "seed"):
            pair["same_" + key] = not pair["changed"][key] if comparable else None
        for key in ("graph", "g2"):
            pair["same_" + key] = x[key] == y[key] if x[key] and y[key] else None
        for key in ("work", "judgments"):
            pair["same_" + key] = x[key] == y[key] if x[key] or y[key] else None
        pair["same_outcome"] = all(x[k] == y[k] for k in ("status", "reason", "grade"))
    common = [k for k, p in pairs.items() if p["both_initially_failed"]]
    agreements = {k: dict(same=sum(p[k] is True for p in pairs.values()),
                          compared=sum(p[k] is not None for p in pairs.values()))
                  for k in pairs[TASKS[0]] if k.startswith("same_")}
    return dict(pairs=pairs, agreements=agreements, both_initially_failed=len(common),
                rescued_common={a: sum(data[a][k]["metrics"]["rescued"] for k in common)
                                for a in (control, candidate)})


def results(root):
    data, summary, settings = {}, {}, {}
    for arm in ROUTES:
        data[arm], summary[arm], settings[arm] = arm_results(root / arm)
        require(all(settings[arm][k] == settings["standard"][k]
                    for k in ("profile", "limits", "source")), arm)
    return dict(summary=summary, comparison={b: comparison(data, a, b) for a, b in PAIRS},
                runs={r["run"]: r for group in data.values() for r in group.values()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(results(parser.parse_args().root), indent=2, sort_keys=True))
