"""Aggregate E6 public ledgers and independent verdicts without loading generated code.

The order clock includes failures. Design time contains its inference subset.
Run-level durations and all comparisons use nanoseconds, summaries show seconds.
A generated repair is counted only after a Generated event for trial > 1.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


ARMS = {"known": ("e5", "compiled"), "specified": ("e5", "compiled"),
        "external": ("single", "partition")}
ORDERS = {"known": [("alpha", 71), ("delta", 193), ("foxtrot", 193)],
          "specified": [(t, s) for s in (71, 193) for t in ("november", "oscar", "papa")],
          "external": [(t, s) for s in (71, 193) for t in ("quartz", "river", "solar")]}


def require(ok, where):
    if not ok:
        raise ValueError(f"inconsistent evidence at {where}")


def digest(data):
    return sha256(data).hexdigest()


def version(obj):
    return digest((json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode())


def ratio(n, d):
    return round(n / d, 6) if d else None


def ledgers(path):
    """Read either the original run folders or their archived bytes."""
    runs = {}
    if (path / "runs").is_dir():
        for folder in (path / "runs").iterdir():
            require(folder.is_dir() and not folder.is_symlink(), folder)
            files = runs[folder.name] = {}
            for item in folder.iterdir():
                require(item.is_file() and not item.is_symlink(), item)
                files[item.name] = item.read_bytes()
    else:
        with ZipFile(path / "ledgers.zip") as archive:
            for item in archive.infolist():
                run, name = item.filename.split("/")
                files = runs.setdefault(run, {})
                require(name not in files, item.filename)
                files[name] = archive.read(item)
    return runs


def evidence(files, row, grade):
    run = row["run"]
    raw = files["manifest.json"]
    manifest = json.loads(raw)
    require(grade["manifest"] == digest(raw) and
            manifest == {k: digest(v) for k, v in files.items() if k != "manifest.json"}, run)
    meta = json.loads(files["summary.json"])
    # Design and order durations are measured outside the sealed runtime.
    require(meta == {k: v for k, v in row.items()
                     if k not in ("run", "delivery", "elapsed_ns", "plan_ns")}, run)
    require(meta["task"] == grade["task"] and meta["status"] == grade["status"] and
            row["delivery"] == manifest.get("delivery.zip") and
            grade["delivered"] == (meta["status"] == "Delivered") == ("delivery.zip" in manifest), run)
    for key, prefix, artifact in (("first", "first_", "first.py"), ("accepted", "", "delivery.zip")):
        verdicts = [grade[prefix + k] for k in ("public", "private")]
        allowed = ("Pass", "Fail", "Inconclusive") if artifact in manifest else ("NotRun",)
        require(all(v in allowed for v in verdicts) and grade[key] == (verdicts == ["Pass", "Pass"]), run)
    require(grade["false_accept"] == ("Fail" in (grade["public"], grade["private"])) and
            grade["inconclusive"] == ("Inconclusive" in grade.values()), run)
    events = list(map(json.loads, files["events.jsonl"].splitlines()))
    require(all(e["run"] == run and e["seq"] == i for i, e in enumerate(events, 1)), run)
    return manifest, events


def graph(files, manifest, row, stats):
    plan = json.loads(files.get("g2.json", b"{}"))
    steps = plan.get("steps", {})
    stats.update(approved=bool(plan), rejected=row["rejected"], no_plan=not plan,
                 orders_with_rejection=row["rejected"] > 0,
                 g3="g3.json" in files, steps=len(steps))
    if plan:
        require(plan["g1"] == manifest["g1.json"] and "qa" in steps and
                plan.get("route", "e5") == row["run"].split("-", 1)[0], row["run"])
        if "g3.json" in files:
            require(json.loads(files["g3.json"])["g2"] == manifest["g2.json"], row["run"])
    for label, op in (("generation", "generate"), ("compose", "compose"), ("qa", "inspect-code")):
        nodes = [s for s in steps.values() if s["op"] == op]
        stats[label + "_steps"] = len(nodes)
        stats[label + "_edges"] = sum(len(s["deps"]) for s in nodes)
    stats["edges_excluding_qa"] = stats["generation_edges"] + stats["compose_edges"]
    stats["edges"] = stats["edges_excluding_qa"] + stats["qa_edges"]
    require(stats["steps"] == sum(stats[k + "_steps"] for k in ("generation", "compose", "qa")),
            row["run"])
    return plan


def activity(events, steps, row, stats):
    initial, previous, usage, accepted = {}, {}, {}, {}
    retention = []
    for phase in ("plan", "production", "repair"):
        for key in ("calls", "inference_ns", "input_tokens", "output_tokens"):
            stats[phase + "_" + key] = 0
    for phase in ("production", "repair", "qa"):
        stats[phase + "_tests"] = stats[phase + "_test_ns"] = 0
    stats.update(repairs=0, identical_repairs=0, repair_commands=0, stages_accepted=0, composed=0,
                 tests_checked=0, qa_rejected=0, truncated=0, repair_local_pass=0)
    for e in events:
        action, d = e["event"], e["details"]
        node = d.get("node")
        if action == "Inference":
            phase = "plan" if e["to"] == "L3" else "repair" if node in previous else "production"
            usage[node] = d
            response = d.get("response", {})
            stats[phase + "_calls"] += 1
            stats[phase + "_inference_ns"] += d["elapsed_ns"]
            # Only a transport fault is charged the reserved ceiling.
            if d["state"] == "fault":
                stats[phase + "_input_tokens"] += d.get("count", 0)
                stats[phase + "_output_tokens"] += d.get("maximum", 0)
            else:
                stats[phase + "_input_tokens"] += response.get("input", 0)
                stats[phase + "_output_tokens"] += response.get("output", 0)
            stats["truncated"] += bool(response.get("limit"))
        elif action == "Generated":
            if d["trial"] == 1:
                call = usage[node]
                initial[node] = dict(seed=call["seed"], output=d["output"],
                                     response=digest(call["response"]["text"].encode()),
                                     message=version(call["message"]),
                                     attempts=steps[node]["attempts"],
                                     hint=bool(steps[node].get("approach")))
            else:
                stats["repairs"] += 1
                stats["identical_repairs"] += d["output"] == previous[node]["output"]
            previous[node] = d
        elif action == "Composed":
            require(accepted == d["parents"], row["run"])
            stats["composed"] += 1
        elif action == "StageAccepted":
            require(d["target"] == previous[node]["output"], row["run"])
            accepted[node] = d["target"]
            stats["stages_accepted"] += 1
        elif action == "Repair":
            stats["repair_commands"] += 1
            # A retained sibling is an already accepted part that gets no later inference.
            if node.startswith("part_"):
                later = {item["details"]["node"] for item in events[e["seq"]:]
                         if item["event"] == "Inference"}
                kept = {k: v for k, v in accepted.items()
                        if k.startswith("part_") and k != node and k not in later}
                if kept:
                    retention.append(dict(seq=e["seq"], repair=node, kept=kept))
        elif action == "Tested":
            phase = "qa" if node == "qa" else "repair" if previous[node]["trial"] > 1 else "production"
            stats[phase + "_tests"] += 1
            stats[phase + "_test_ns"] += d["elapsed_ns"]
            stats["tests_checked"] += d["result"].get("checked", 0)
            stats["qa_rejected"] += phase == "qa" and d["result"]["verdict"] != "Pass"
            stats["repair_local_pass"] += phase == "repair" and d["result"]["verdict"] == "Pass"
    stats.update(repairs_retaining_siblings=len(retention), orders_retaining_siblings=bool(retention),
                 siblings_retained=sum(len(r["kept"]) for r in retention))
    for key in ("calls", "inference_ns", "input_tokens", "output_tokens"):
        require(sum(stats[phase + "_" + key] for phase in ("plan", "production", "repair")) ==
                row[key], row["run"] + " " + key)
    require(stats["plan_calls"] == row["plan_calls"] and stats["repair_commands"] == row["repairs"]
            and sum(e["event"] == "PlanRejected" for e in events) == row["rejected"]
            and sum(stats[k + "_tests"] for k in ("production", "repair", "qa")) == row["tools"]
            and sum(stats[k + "_test_ns"] for k in ("production", "repair", "qa")) == row["test_ns"],
            row["run"])
    return initial, retention


def measure(row, grade, files):
    manifest, events = evidence(files, row, grade)
    stats = Counter({key: row[key] for key in ("calls", "input_tokens", "output_tokens", "tools",
                    "inference_ns", "test_ns", "plan_ns", "elapsed_ns", "reused", "recoveries", "intervention")})
    plan = graph(files, manifest, row, stats)
    initial, retention = activity(events, plan.get("steps", {}), row, stats)
    owners = (plan.get("proposal") or {}).get("owners")
    if owners:
        proposals = [e["details"]["response"]["text"] for e in events if e["event"] == "Inference"
                     and e["to"] == "L3" and e["details"]["state"] == "ok"]
        require(json.loads(proposals[-1]) == plan["proposal"] and plan["route"] == "partition" and
                len(set(owners.values())) == stats["generation_steps"] >= 2, row["run"])
    first, good = grade["first"], grade["accepted"]
    attempted = stats["repairs"] > 0
    stats.update(n=1, partition_good=bool(owners and stats["composed"] and good),
                 first=first, initial_missing="first.py" not in files, initial_failed=not first,
                 attempted=attempted, rescued=not first and attempted and good,
                 cut_without_repair=not first and not attempted, accepted=good, final_failed=not good,
                 delivered=grade["delivered"], escaped=grade["false_accept"],
                 inconclusive=grade["inconclusive"],
                 delivery_inconclusive="Inconclusive" in (grade["public"], grade["private"]),
                 grading_ns=grade["elapsed_ns"], unsuccessful_ns=0 if good else row["elapsed_ns"],
                 tokens=row["input_tokens"] + row["output_tokens"],
                 plan_tokens=stats["plan_input_tokens"] + stats["plan_output_tokens"],
                 other_ns=row["elapsed_ns"] - row["inference_ns"] - row["test_ns"],
                 repair_ns=stats["repair_inference_ns"] + stats["repair_test_ns"])
    require(0 <= stats["plan_inference_ns"] <= row["plan_ns"] <= row["elapsed_ns"]
            and row["elapsed_ns"] > 0
            and stats["other_ns"] >= 0, row["run"])
    return dict(run=row["run"], task=row["task"], seed=row["seed"], status=row["status"],
                reason=row["reason"], owners=owners, metrics=dict(stats), initial=initial, retention=retention,
                first_module=manifest.get("first.py"), attachment=row["attachment"],
                grade={k: grade[k] for k in ("first_public", "first_private", "public", "private", "private_hash")})


def arm_results(path, suite):
    rows = list(map(json.loads, (path / "timing.jsonl").read_bytes().splitlines()))
    grades = json.loads((path / "grade.json").read_bytes())
    settings = json.loads((path / "settings.json").read_bytes())
    runs = ledgers(path)
    require(settings["suite"] == suite and settings["route"] == path.name and
            [(r["task"], r["seed"]) for r in rows] == ORDERS[suite] and
            {r["run"] for r in rows} == grades.keys() == runs.keys() and len(rows) == len(runs), path)
    result = {}
    for row in rows:
        require(row["profile"] == version(settings["profile"]) and
                row["run"] == f'{path.name}-{row["task"]}-{row["seed"]}', path)
        name = row["run"]
        result[row["task"], row["seed"]] = measure(row, grades[name], runs[name])
    return result, settings


def summarize(rows):
    t = Counter()
    for row in rows:
        t.update(row["metrics"])
    summary = {k[:-3] + "_s" if k.endswith("_ns") else k:
               round(v / 1e9, 6) if k.endswith("_ns") else v for k, v in t.items()}
    summary.update(first_rate=ratio(t["first"], t["n"]), final_rate=ratio(t["accepted"], t["n"]),
                   escape_rate=ratio(t["escaped"], t["delivered"]),
                   rescue_rate=ratio(t["rescued"], t["initial_failed"]),
                   rework_success=ratio(t["rescued"], t["attempted"]),
                   plan_fraction_elapsed=ratio(t["plan_ns"], t["elapsed_ns"]),
                   plan_fraction_tokens=ratio(t["plan_tokens"], t["tokens"]),
                   good_per_hour=ratio(3600 * 10**9 * t["accepted"], t["elapsed_ns"]),
                   end_states=Counter(row["status"] for row in rows),
                   stops=Counter(row["reason"] for row in rows if row["reason"]))
    return summary, t


def matched(left, right):
    require(left["attachment"] == right["attachment"] and
            left["grade"]["private_hash"] == right["grade"]["private_hash"], left["run"])
    a, b = left["initial"], right["initial"]
    shared = a.keys() & b.keys()
    changed = {field: sorted(k for k in shared if a[k][field] != b[k][field])
               for field in ("seed", "message", "response", "output", "hint", "attempts")}
    comparable = left["first_module"] and right["first_module"]
    x, y = left["metrics"], right["metrics"]
    return dict(control=left["run"], candidate=right["run"], shared_steps=len(shared),
                control_only=sorted(a.keys() - shared), candidate_only=sorted(b.keys() - shared),
                changed=changed, same_first_module=left["first_module"] == right["first_module"]
                if comparable else None, both_initially_failed=not x["first"] and not y["first"],
                gained=bool(y["accepted"] and not x["accepted"]), lost=bool(x["accepted"] and not y["accepted"]))


def compare(root, suite):
    arms = ARMS[suite]
    data, summary, totals, settings = {}, {}, {}, {}
    for arm in arms:
        data[arm], settings[arm] = arm_results(root / suite / arm, suite)
        summary[arm], totals[arm] = summarize(data[arm].values())
    a, b = arms
    require(all(settings[a][k] == settings[b][k] for k in ("profile", "limits")), suite)
    pairs = {key: matched(data[a][key], data[b][key]) for key in ORDERS[suite]}
    common = [key for key, pair in pairs.items() if pair["both_initially_failed"]]
    rescued = {arm: sum(data[arm][k]["metrics"]["rescued"] for k in common) for arm in arms}
    counts = {k: sum(p[k] for p in pairs.values()) for k in ("lost", "gained", "shared_steps")}
    counts.update(both_initially_failed=len(common), rescued_common=rescued,
                  changed_steps={k: sum(len(p["changed"][k]) for p in pairs.values())
                                 for k in next(iter(pairs.values()))["changed"]})
    runs = [r for arm in arms for r in data[arm].values()]
    require(len({r["run"] for r in runs}) == len(runs), suite)
    result = dict(summary=summary, comparison=counts,
                  pairs={f"{t}-{s}": p for (t, s), p in pairs.items()},
                  runs={r["run"]: r for r in runs})
    return result, totals


def results(root):
    output, totals = {}, {}
    for suite in ARMS:
        output[suite], totals[suite] = compare(root, suite)
    # Exact comparisons precede rounding. Regression and safety have separate evidence.
    conditions = {}
    for suite in ("specified", "external"):
        control, candidate = ARMS[suite]
        a, b = totals[suite][control], totals[suite][candidate]
        criteria = dict(higher_productivity=b["accepted"] * a["elapsed_ns"] > a["accepted"] * b["elapsed_ns"],
                        accepted_not_lower=b["accepted"] >= a["accepted"],
                        escapes_not_higher=b["escaped"] <= a["escaped"],
                        deliveries_conclusive=b["delivery_inconclusive"] == 0)
        if suite == "specified":
            common = output[suite]["comparison"]["rescued_common"]
            criteria.update(less_design_time=b["plan_ns"] < a["plan_ns"],
                            no_known_loss=output["known"]["comparison"]["lost"] == 0,
                            common_rescues_not_lower=common[candidate] >= common[control])
        else:
            criteria["partition_good"] = b["partition_good"] > 0
        conditions[candidate] = dict(criteria=criteria, met=all(criteria.values()))
    return dict(**output, performance_conditions=conditions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(results(parser.parse_args().root), indent=2, sort_keys=True))
