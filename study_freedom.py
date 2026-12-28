"""Describe E49–55 public receipts offline, after the campaign's own receipt check.

Prefix lengths count consecutive complete calls. Requests match on seed, prompt
digest and input count. Responses must also match raw text. Neither test uses
the output cap. A missing response stops both comparisons. Null grades mean
unavailable. Costs include every run, with undelivered work also shown separately.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile


MODES = ["agent", "room", "wide", "supervised"]


def require(ok, where):
    if not ok:
        raise ValueError(f"inconsistent receipt at {where}")


def run(archive, cohort, mode, key, record):
    job = key + "/runs/job/"
    ticket = json.loads(archive.read(key + ".json"))
    manifest = archive.read(job + "manifest.json")
    require((ticket["key"], ticket["mode"], ticket["cohort"]) == (key, mode, cohort)
            and ticket["manifest"] == sha256(manifest).hexdigest() == record["manifest"], job)
    hashes = json.loads(manifest)

    def checked(name):
        raw = archive.read(job + name)
        require(sha256(raw).hexdigest() == hashes[name], job + name)
        return raw

    objective = json.loads(checked("objective.json"))
    material = json.loads(checked("g3.json"))["material"] or {}
    usage = json.loads(checked("summary.json"))
    events = [json.loads(line) for line in checked("events.jsonl").splitlines()]

    def details(name):
        return [e["details"] for e in events if e["event"] == name]

    calls, tools = details("Inference"), details("Tool")
    require(usage == record["usage"] and objective["mode"] == mode
            and usage["calls"] == len(calls) and usage["tools"] >= len(tools)
            and usage["inference_ns"] == sum(c["elapsed_ns"] for c in calls)
            and usage["test_ns"] == sum(t["elapsed_ns"] for t in tools)
            and ticket["production_ns"] + ticket["verification_ns"] == ticket["elapsed_ns"] == record["elapsed_ns"]
            and ticket["cpu_ns"] == record["cpu_ns"], job)
    costs = {k: v for k, v in usage.items() if type(v) is int}
    costs.update(wall_ns=record["elapsed_ns"], cpu_ns=record["cpu_ns"], exam_ns=record["exam_ns"],
                 production_ns=ticket["production_ns"], verification_ns=ticket["verification_ns"],
                 missing_tool_results=usage["tools"] - len(tools))
    responses = [c.get("response") for c in calls]
    texts = [r["text"] for r in responses if r]
    capped = [c["node"] for c, r in zip(calls, responses) if r and r["limit"]]
    used = dict(calls=usage["calls"], tools=usage["tools"], planning_calls=usage["plan_calls"],
                tokens=usage["input_tokens"] + usage["output_tokens"], output=usage["output_tokens"],
                seconds=ticket["production_ns"] / 1e9,
                call_seconds=max((c["elapsed_ns"] for c in calls), default=0) / 1e9,
                per_call=max((r["output"] for r in responses if r), default=0),
                context=max((r["input"] + r["output"] for r in responses if r), default=0))
    workspace = material.get("workspace")
    history = workspace["history"] if workspace else []
    grades = record["grades"]
    first = grades.get("first", {}).get("passed")
    current = grades.get("current", {}).get("passed")
    delivered = bool(record["file"])
    require(delivered == (usage["status"] == "Review" and current is True), job)
    row = dict(first=first, current=current, delivered=delivered, status=usage["status"],
               terminal=usage["reason"] or ("Delivered" if delivered else "independent rejection"),
               workspace_stop=material.get("terminal"), changed=material.get("changed"),
               routes=[r["proposal"]["action"] for r in details("Route")],
               operations=[e["step"]["action"] for e in details("Execute")],
               workspace_ops=[h["operation"] for h in history],
               workspace_repeats=sum(h["repeat"] for h in history) if workspace else None,
               final_repeat_streak=workspace["repeated"] if workspace else None,
               repeated_texts=len(texts) - len(set(texts)),
               stages=[c["node"] for c in calls], maximum=[c.get("maximum") for c in calls],
               limit=[r["limit"] if r else None for r in responses],
               output=[r["output"] if r else None for r in responses], capped=capped,
               used=used, limits=objective["limits"], resources=costs)
    if workspace and "findings" in workspace:
        pair = workspace["pair"]
        row["observations"] = dict(scopes=Counter(f["scope"] for f in workspace["findings"]),
                                   measurement=pair.get("state"),
                                   intervention_calls=sum(c["node"] == "instrument" for c in calls),
                                   measurement_runs=row["operations"].count("measure"))
    return row, responses, ticket["attachment"]


def prefix(left, right, *fields):
    count = 0
    for a, b in zip(left, right):
        if not a or not b or any(a[k] != b[k] for k in fields):
            break
        count += 1
    return count


def totals(rows):
    def costs(failed_only):
        amounts = Counter()
        for row in rows:
            if not failed_only or not row["delivered"]:
                amounts.update(row["resources"])
        return amounts

    return dict(n=len(rows), first_pass=sum(r["first"] is True for r in rows),
                current_pass=sum(r["current"] is True for r in rows),
                missing_first=sum(r["first"] is None for r in rows),
                missing_current=sum(r["current"] is None for r in rows),
                delivered=sum(r["delivered"] for r in rows),
                stages=Counter(s for r in rows for s in r["stages"]),
                cap_hits=sum(len(r["capped"]) for r in rows),
                resources=costs(False), undelivered_resources=costs(True))


def summarize(root):
    campaign = json.loads((root / "campaign.json").read_bytes())
    results = json.loads((root / "results.json").read_bytes())
    modes, arms = campaign["modes"], results["arms"]
    require(modes in (["audiencefirst","readback"], ["isolateunit","tracepair"], ["retrywhole","omittrial"], ["audiencefirst","deliveronly"], ["renewlong","recombine"], ["renewlong","comparelong"], ["isolateunit","comparetrial"], ["replan","testinput"], ["replan","rebasefacts"], ["outcome","audiencefirst"], ["outcome","redirectuse"], ["observedpair","replan"], ["planonly","observedpair"], ["outcome","varylab"], ["isolateunit","renewlong","learnlong"], ["translate","effective"], ["isolateunit","usecurrent"], ["factor","sharedcase"], ["outcome","sharedtext"], ["isolateunit","sharedrule"], ["openlab","catalog","modeling"], ["catalog","modeling"], ["catalog","relational"], ["relational","carry"], ["carry","composefacts"], ["carry","recompose"], ["carry","purpose"], ["purpose","respond"], ["carry","outcome"], ["outcome","retaintext"], ["varylab"], ["openlab","varylab"], ["pivot"], ["reinvest"], ["openlab","reinvest"], ["bound"], ["graft"], ["openlab","steer"], ["openlab","relay"], ["fullview"], ["openlab","pivot"], ["openlab","construct"], ["openlab","retrywhole","isolateunit"], ["retrywhole","isolateunit","assembleunits"], ["isolateunit","reprobe"], ["isolateunit","exemplify"], ["toolroom","derive"], ["atelier","synthesize"], ["atelier","translate"], ["atelier","translate","refine"], ["translate","groundcase"], ["translate","constructive"], ["translate","constructive","compactcase"], ["translate","constructive","progressive"], ["constructive","progressive"], ["progressive","reconstruct"], ["constructive","shortcircuit"], ["constructive","factor"], ["isolateunit","keepunit"], ["measure"], ["roam","grounded"], ["parallelview"], ["anticipate"], ["fork","crosscheck"], ["whole","fork"], ["roam","rederive"], ["roomier","sustain"], ["align","ladder"], ["roomier","foothold"], ["common","relink"], ["recount","align"], ["common","reframe"], ["deduce","recount"], ["module","common","retire"], ["outline","relate"], ["spacious","outline"], ["frontier","amend"], ["amend"], ["spacious","frontier"], ["frontier"], ["weave","recover"], ["recover"], ["pieces","weave"], ["weave"], ["spacious","pieces"], ["exhibit"], ["longtrial"], ["occlude"], ["discover"], ["resample","discover"], ["isolate"], ["resample","isolate","accumulate"], ["resample","accumulate"], ["capture"], ["rehearse"], ["make"], ["compose","make"], ["pickup"], ["refit"], ["loom","refit"], ["prior","pattern"], ["compose"], ["wide","compose"], ["splice"], ["mirror","loom"], ["mirror"], ["redirect","mirror"], ["stress"], ["prior","stress"], ["redirect"], ["bridge","redirect"], ["revisit"], ["prior","bridge"], ["wide","bridge"], ["lens","split"], ["lens"], ["field","lens"], ["query","field","lens"], ["desk", "query"], ["field"], ["desk", "query", "field"], ["query", "field"], MODES[:2], MODES[:3], MODES, ["supervised", "recast"], ["informed"], ["wide", "recast", "adaptive"],
                     ["prospective"], ["wide", "prospective"], ["rebuild"], ["transfer"], ["wide", "fluid", "transfer"],
                     ["workshop"], ["wide", "transfer", "workshop"],
                     ["wide", "prospective", "rebuild"]) and set(modes) == arms.keys() == results["archives"].keys(), root)
    orders = {key: {} for key in sorted(arms[modes[0]])}
    counts, traces, inputs = {}, {}, {}
    for mode in modes:
        blob = (root / (mode + ".zip")).read_bytes()
        require(sha256(blob).hexdigest() == results["archives"][mode] and arms[mode].keys() == orders.keys(), mode)
        with ZipFile(BytesIO(blob)) as archive:
            for key, order in orders.items():
                order[mode], traces[key, mode], attachment = run(
                    archive, campaign["cohort"], mode, key, arms[mode][key])
                require(attachment == inputs.setdefault(key, attachment), key)
        counts[mode] = totals([order[mode] for order in orders.values()])

    pairs = {}
    for left, right in zip(modes, modes[1:]):
        comparison = pairs[f"{left}_vs_{right}"] = {}
        for key in orders:
            a, b = traces[key, left], traces[key, right]
            comparison[key] = dict(calls=[len(a), len(b)],
                                   request_prefix=prefix(a, b, "seed", "prompt", "input"),
                                   response_prefix=prefix(a, b, "seed", "prompt", "input", "text"))
    return dict(totals=counts, pairs=pairs, orders=orders)


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
