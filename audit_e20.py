"""Replay public ledgers on their original controllers, with optional blind rescore."""
import argparse
from collections import Counter
from importlib import import_module
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_e5 import accept, exposure
from audit_e6 import freeze, public_grade, untimed
from audit_e8 import files
from audit_e9 import Replay, rescore
from bench_e20 import ORDERS
from cpe.generative.llama import Local
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version
from recheck_e7 import unpack

# Never let a trace choose what code to execute.
CONTROLLERS = {
    21: dict(clean="0464ffe041587e22ae8f3da3e6823a8f4fe00c7d",
             synthesis="07d3a0f5ce6347cb26713a7e6ff78b456f117fc8",
             replan="6ebe63e5d51ff5594bf8d96f835dc75b43cbe094"),
    20: dict(clean="0464ffe041587e22ae8f3da3e6823a8f4fe00c7d",
             synthesis="07d3a0f5ce6347cb26713a7e6ff78b456f117fc8"),
}
PROFILE = Local("q40").profile


def structure(record, mode):
    """Count operations feeding at least two distinct outputs, not repeated operands."""
    if "g2.json" not in record:
        return []
    g2 = decode(record["g2.json"])
    require(g2["plugins"]["slots"]["harness"]["id"] == mode, "harness")
    if mode == "clean":
        require(g2["route"] == "single", "baseline route")
        return []
    require(g2["route"] == "synthesis" and g2["g1"] == digest(record["g1.json"]), "G2")
    result, parent = [], None
    for graph in g2["revisions"]:
        nodes = graph["nodes"]
        require(graph["g1"] == g2["g1"] and graph["parent"] == parent, "revision chain")
        parent = version(graph)
        depth, upstream = {}, {}
        for key in graph["schedule"]:
            node = nodes[key]
            deps = {k for k in node["args"] if k in nodes}
            require(key == "_n"+version(node)[:16] and key not in depth
                    and set(node["deps"]) == deps <= depth.keys(), "invalid schedule")
            depth[key] = 1 + max((depth[k] for k in deps), default=0)
            upstream[key] = {key}.union(*(upstream[k] for k in deps))
        usage = Counter()
        for key in graph["outputs"].values():
            usage.update(upstream[key])
        require(depth.keys() == usage.keys() == nodes.keys(), "unreachable nodes")
        result.append(dict(ref=parent, nodes=len(nodes), depth=max(depth.values()),
                           shared=sum(n >= 2 for n in usage.values())))
    require(result and g2["active"] == parent, "active revision")
    return result


def replay(line, mode, path, src, record, stats, *, spent_ns=None):
    """Recheck model request, limits, governance and every decision, even on non-deliveries."""
    events = list(map(decode, record["events.jsonl"].splitlines()))
    calls, tests = exposure(events, stats, {}, 71, profile=PROFILE)
    require(all(type(c["elapsed_ns"]) is int and c["elapsed_ns"] > 0 for c in calls + tests)
            and all(c["state"] in {"ok", "fault"} for c in calls)
            and sum(c["node"] == "plan" for c in calls) == stats["plan_calls"] <= 2,
            "meter history")
    model = Replay(PROFILE, calls)
    request = decode(read(src))["request"]
    choice = line.runtime.plugins.Selection(harness=mode)
    options = {} if spent_ns is None else dict(spent_ns=spent_ns, expected_attachment=stats["attachment"])
    line.runtime.submit(line.plant, path.name, request, src, model, seed=71,
                        selection=choice, route="single", **options)
    require(next(model.calls, None) is None and
            untimed(files(line.plant.lookup(path.name))) == untimed(record), "public replay drift")
    if stats["status"] == "Delivered":
        require(line.verify(path, src, request) == dict(
            run=path.name, package=digest(record["delivery.zip"]), status="Verified"), "delivery replay")
    details = {}
    if mode in ("replan", "menu"):
        search = [e["details"] for e in events if e["event"] == "Alternatives"]
        require(len(search) <= 1, "search limit")
        details = {k: sum(d[k] for d in search) for k in ("transitions", "reductions", "combinations")}
        details.update(searches=len(search),
                       rejected_designs=sum(e["event"] == "RejectedPlan" for e in events),
                       invalidated=sum(len(e["details"]["nodes"]) for e in events
                                       if e["event"] == "Invalidated"))
    return dict(**details, lowerings=sum(e["event"] == "Lowered" for e in events),
                plan_ns=sum(c["elapsed_ns"] for c in calls if c["node"] == "plan"),
                first_inference=version({k: v for k, v in calls[0].items() if k != "elapsed_ns"})
                if calls else None)


def measure(line, mode, path, grader, worker, pins, elapsed, grade, *, spent_ns=None):
    task = path.name
    src = grader.PUBLIC / (task + ".json")
    manifest = audit(path)
    record = files(path)
    stats = decode(record["summary.json"])
    require(stats["task"] == grade["task"] == task and stats["status"] == grade["status"]
            and stats["arm"] == "B" and stats["seed"] == 71 and not stats["intervention"]
            and stats["attachment"] == digest(read(src)) == grader.PUBLIC_HASHES[task]
            and stats["profile"] == version(PROFILE), "order or model binding")
    accept(record, grade, direct=False)
    for key in ("delivery.zip", "permit.json", "gate.json"):
        require((key in manifest) == grade["delivered"] == (stats["status"] == "Delivered"),
                "shipment")
    public_grade(worker, True, src, record, grade, pins)
    for prefix in ("first_", ""):
        n = grade[prefix + "private_checked"]
        require(n <= 24 and (grade[prefix + "private"] != "Pass" or n == 24), "blind coverage")
    history = replay(line, mode, path, src, record, stats, spent_ns=spent_ns)

    require(type(elapsed) is int and 0 < stats["inference_ns"] + stats["test_ns"] <= elapsed
            and (elapsed <= 100 * 10**9 or not grade["delivered"])
            and type(grade["elapsed_ns"]) is int and grade["elapsed_ns"] > 0, "clock")
    metrics = {k: stats[k] for k in ("input_tokens", "output_tokens", "inference_ns", "test_ns",
                                     "calls", "plan_calls", "tools", "repairs", "recoveries", "reused")}
    metrics.update(elapsed_ns=elapsed, control_ns=elapsed-stats["inference_ns"]-stats["test_ns"],
                   grading_ns=grade["elapsed_ns"], unsuccessful_ns=0 if grade["accepted"] else elapsed,
                   first=grade["first"], delivered=grade["delivered"], accepted=grade["accepted"],
                   escapes=grade["false_accept"], inconclusive=grade["inconclusive"],
                   rescued=grade["accepted"] and not grade["first"])
    return dict(metrics, **history, revisions=structure(record, mode),
                status=stats["status"], reason=stats["reason"], manifest=grade["manifest"],
                first_sha256=manifest.get("first.py"), delivery=manifest.get("delivery.zip"))


def summarize(rows, startup):
    total = {}
    for key, value in next(iter(rows.values())).items():
        if isinstance(value, int):
            total[key] = sum(row[key] for row in rows.values())
    total.update(n=len(rows), initial_failed=len(rows)-total["first"], failed=len(rows)-total["accepted"],
                 tokens=total["input_tokens"]+total["output_tokens"], startup_ns=startup)
    total = {k[:-3]+"_s" if k.endswith("_ns") else k: v/1e9 if k.endswith("_ns") else v
             for k, v in total.items()}
    total.update(good_per_hour=3600*total["accepted"]/total["elapsed_s"])
    return total


def cohort(root, folder, era, mode, grader, worker, held):
    ref = CONTROLLERS[era][mode]
    require(len(ref) == 40, "missing source pin")
    unpack(folder/mode/"traces.zip", root)
    require({p.name for p in root.iterdir()} == {"runs", "grade.json", "times.json"}, "archive")
    grades = decode(read(root/"grade.json"))
    times = decode(read(root/"times.json"))
    tasks = ORDERS[era].split()
    require(times["ref"] == ref and times["mode"] == mode
            and type(times["startup_ns"]) is int and times["startup_ns"] > 0
            and {p.name for p in (root/"runs").iterdir()} == set(tasks) == grader.PUBLIC_HASHES.keys()
            == grades.keys() == times["orders"].keys(), "cohort or controller binding")
    line = freeze(root, ref)
    pins, rows = {}, {}
    for task in tasks:
        rows[task] = measure(line, mode, root/"runs"/task, grader, worker, pins,
                             times["orders"][task], grades[task])
    # E20 committed grading.json in order-of-submission; later suites sort keys.
    commitment = (json.dumps(pins, sort_keys=era != 20, indent=2) + "\n").encode()
    require(digest(commitment) == grader.PINS, "blind grade commitment")
    if held:
        rescore(root, grader, held)
    total = summarize(rows, times["startup_ns"])
    print(f'{mode}: {total["accepted"]}/{total["n"]} accepted, {total["escapes"]} escapes, '
          f'{total["elapsed_s"]:.3f}s, {total["tokens"]} tokens, {total["good_per_hour"]:.2f}/h')
    return dict(controller=ref, total=total, runs=rows)


def check(era, held, write):
    grader = import_module(f"grade_e{era}")
    folder = Path(__file__).resolve().parent/f"records/e{era}"
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        worker = root/"worker.py"
        save_new(worker, grader.inspector()[1])
        groups = {mode: cohort(root/mode, folder, era, mode, grader, worker, held)
                  for mode in CONTROLLERS[era]}
    products = {f"{mode}-{task}.zip": row["delivery"] for mode, group in groups.items()
                for task, row in group["runs"].items() if row["delivered"]}
    require({p.name: digest(read(p)) for p in (folder/"products").iterdir()} == products,
            "product inventory")
    report = encode(dict(groups=groups, model=PROFILE, grading=grader.PINS))
    target = folder/"results.json"
    if write:
        save_new(target, report)
    require(read(target) == report, "changed metrics")
    print("PASS E" + str(era), "public replay, costs and products",
          "with independent regrading" if held else "(recorded private verdicts)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("era", type=int, choices=CONTROLLERS)
    parser.add_argument("--held", type=Path)
    parser.add_argument("--write", action="store_true")
    check(**vars(parser.parse_args()))
