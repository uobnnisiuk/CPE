"""Describe budget use in E45–48 from public tickets and event logs only.

Run python3 -B audit_headroom.py to print the report. No replay or regrading.
Each arm/order is one run, including blocked work and repeated prompts. Cross-check
archive, manifest, usage and timing receipts. Use production time for the deadline,
count tool requests even without a returned observation, and measure context per
inference (input + output). Unused run allowances cannot be pooled or reallocated.

Stage caps are actual call maxima. A hit is the backend's response.limit flag.
Extra token room at that instant is the minimum residual across context, cumulative
tokens and cumulative output, ignoring time and future calls. Failure means no
delivery. Missing current grades are counted separately. These are descriptive
counts across different workflows and tasks, with no attribution of failures.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile


def require(ok, location):
    if not ok:
        raise ValueError(f"inconsistent receipt at {location}")


def read_run(archive, campaign, mode, key, receipt):
    job = f"{key}/runs/job/"
    ticket = json.loads(archive.read(key + ".json"))
    raw = archive.read(job + "manifest.json")
    require(ticket["key"] == key and ticket["mode"] == mode and ticket["cohort"] == campaign["cohort"]
            and ticket["manifest"] == sha256(raw).hexdigest() == receipt["manifest"], job)
    manifest = json.loads(raw)

    def checked(name):
        blob = archive.read(job + name)
        require(sha256(blob).hexdigest() == manifest[name], job + name)
        return blob

    objective = json.loads(checked("objective.json"))
    limits = objective["limits"]
    usage = json.loads(checked("summary.json"))
    events = [json.loads(line) for line in checked("events.jsonl").splitlines()]
    calls = [e["details"] for e in events if e["event"] == "Inference"]
    planning = sum(e["to"] == "L3" for e in events if e["event"] == "Inference")
    tools = [e["details"] for e in events if e["event"] == "Tool"]
    require(objective["mode"] == mode and usage == receipt["usage"]
            and len(calls) == usage["calls"] and planning == usage["plan_calls"]
            and len(tools) <= usage["tools"]
            and (len(tools) == usage["tools"] or usage["status"] == "Blocked")
            and sum(c["elapsed_ns"] for c in calls) == usage["inference_ns"]
            and sum(t["elapsed_ns"] for t in tools) == usage["test_ns"], job)
    production = ticket["production_ns"]
    require(production + ticket["verification_ns"] == ticket["elapsed_ns"] == receipt["elapsed_ns"]
            and usage["inference_ns"] + usage["test_ns"] <= production <= limits["seconds"] * 10**9, job)

    inputs = outputs = 0
    capped = {}
    for number, call in enumerate(calls, 1):
        response = call["response"]
        require(call["state"] == "ok" and call["number"] == number
                and response["input"] == call["count"] and type(response["limit"]) is bool
                and 0 <= response["output"] <= call["maximum"], job)
        inputs += response["input"]
        outputs += response["output"]
        room = min(limits["context"] - response["input"] - response["output"],
                   limits["tokens"] - inputs - outputs, limits["output"] - outputs)
        require(room >= call["maximum"] - response["output"], job)
        if response["limit"]:
            capped[call["node"]] = room
    require(inputs == usage["input_tokens"] and outputs == usage["output_tokens"]
            and len(capped) == sum(c["response"]["limit"] for c in calls), job)
    used = dict(calls=len(calls), tools=usage["tools"], output=outputs, tokens=inputs + outputs,
                seconds=production / 10**9)
    require(all(0 <= value <= limits[k] for k, value in used.items()), job)

    grades = receipt["grades"]
    first = grades["first"]["passed"]
    delivered = bool(receipt["file"])
    expected = usage["status"] == "Review" and grades["current"]["passed"]
    require(type(first) is bool and delivered is expected, job)
    return dict(limits=limits, used=used, calls=calls, planning=planning, capped=capped, first=first,
                delivered=delivered, missing_current="current" not in grades,
                missing_tool_results=usage["tools"] - len(tools))


def read_trial(base, variant):
    campaign = json.loads((base / "campaign.json").read_bytes())
    results = json.loads((base / "results.json").read_bytes())
    arms = results["arms"]
    require({"agent", variant} == set(campaign["modes"]) == arms.keys() == results["archives"].keys()
            and arms["agent"].keys() == arms[variant].keys(), base)
    runs = {}
    for mode, rows in arms.items():
        path = base / (mode + ".zip")
        blob = path.read_bytes()
        require(sha256(blob).hexdigest() == results["archives"][mode], path)
        with ZipFile(BytesIO(blob)) as archive:
            for key, receipt in rows.items():
                runs[f"{base.name}/{mode}/{key}"] = read_run(archive, campaign, mode, key, receipt)
    return runs


def stage(calls):
    hits = sum(c["response"]["limit"] for c in calls)
    return dict(calls=len(calls), input=sum(c["count"] for c in calls),
                output=sum(c["response"]["output"] for c in calls),
                allocated_output=sum(c["maximum"] for c in calls),
                cap_hits=hits, cap_rate=round(hits / len(calls), 4))


def summarize(runs):
    limits = runs[0]["limits"]
    n = len(runs)
    by_node = defaultdict(list)
    for run in runs:
        for call in run["calls"]:
            by_node[call["node"]].append(call)
    peak = max(c["count"] + c["response"]["output"] for r in runs for c in r["calls"])
    used = {k: sum(r["used"][k] for r in runs) for k in runs[0]["used"]}
    unused = {k: limits[k] * n - value for k, value in used.items()}
    for values in (used, unused):
        values["seconds"] = round(values["seconds"], 3)
    failures = [r for r in runs if not r["delivered"]]
    return dict(runs=n, used=used, unused=unused, peak_context=peak,
                runs_by_planning_calls=Counter(str(r["planning"]) for r in runs),
                missing_tool_results=sum(r["missing_tool_results"] for r in runs),
                failures=len(failures), missing_current=sum(r["missing_current"] for r in runs),
                failures_with_cap=sum(bool(r["capped"]) for r in failures),
                deliveries_with_cap=sum(bool(r["capped"]) for r in runs if r["delivered"]),
                first_to_delivery={
                    outcome: dict(delivered=sum(r["first"] == passed and r["delivered"] for r in runs),
                                  undelivered=sum(r["first"] == passed for r in failures))
                    for outcome, passed in (("pass", True), ("fail", False))},
                stages={k: stage(v) for k, v in by_node.items()})


def audit(root):
    variants = {"e45": "contrast", "e46": "guided", "e47": "inquiry", "e48": "reconcile"}
    trials = {era: read_trial(root / "records" / era, mode) for era, mode in variants.items()}
    rows = {key: row for trial in trials.values() for key, row in trial.items()}
    runs = list(rows.values())
    limits = runs[0]["limits"]
    require(all(r["limits"] == limits for r in runs), "common limits")
    total = summarize(runs)
    total["all_stages"] = stage([c for r in runs for c in r["calls"]])
    minimum = {k: round(limits[k] - max(r["used"][k] for r in runs), 3) for k in total["used"]}
    minimum["context"] = limits["context"] - total["peak_context"]
    return dict(limits=limits, total=total, minimum_unused=minimum,
                runs_at_limit={k: [key for key, r in rows.items() if r["used"][k] == limits[k]]
                               for k in total["used"] if minimum[k] == 0},
                token_room_at_cap={key: r["capped"] for key, r in rows.items() if r["capped"]},
                trials={era: summarize(list(trial.values())) for era, trial in trials.items()})


if __name__ == "__main__":
    print(json.dumps(audit(Path(__file__).resolve().parent), sort_keys=True, indent=2))
