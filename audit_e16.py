"""Reconstruct the logical working set separately from actual metered production."""
import argparse
from importlib import import_module
from pathlib import Path

from bench_e16 import schedule
from cpe.plant import decode, encode, read, require, version
import order_trials as trials
import grade_e14
import grade_e15
import grade_e16

GRADERS = {"e14": grade_e14, "e15": grade_e15, "e16": grade_e16}


def observe(line, case, path):
    """Replay the accepted operations in executed order, without reading held data."""
    get = lambda k: decode(read(path/(k+".json")))
    c = get("g1")["contract"]
    graph, trace = get("g2")["steps"], get("g3")["lineage"]
    args_for = import_module(line.__package__+".harness").arguments
    inputs = line.unpack(read(case.source), case.source.name)
    bank = line.engine.install(decode(read(line.HERE/"training.json")), ())
    events = [decode(b) for b in read(path/"events.jsonl").splitlines()]
    work = [e["details"]["node"] for e in events if e["event"] == "work"]
    retired = {e["details"]["node"]: e["details"]["released"]
               for e in events if e["event"] == "last-use"}
    require(set(work) == trace.keys() and len(work) == len(trace), "unexpected work")
    live, sizes, snapshots = {}, {}, []
    for node in work:
        stage = graph[node]
        args = args_for(stage, inputs, c, live)
        require(version(args) == trace[node]["input"], "stale input")
        output = bank.items[trace[node]["device"]].run(*args)
        require(version(output) == trace[node]["output"], "device output")
        # Old scope is the entire prior value map. New scope is explicitly declared.
        names = stage.get("observe", live.keys())
        context = {p: live[p] for p in names}
        live[node] = output
        sizes[node] = len(encode(output))
        for key, pin in retired.get(node, {}).items():
            require(version(live.pop(key)) == pin, "release pin")
        retained = sum(sizes[k] for k in live if k not in c["products"])
        snapshots.append(dict(node=node, context_bytes=len(encode(context)), retained_bytes=retained))
    if case.key.startswith("new-"):
        require(set(live) == set(c["products"]), "residual intermediates")
    return dict(context_bytes=sum(x["context_bytes"] for x in snapshots),
                peak_bytes=max(x["retained_bytes"] for x in snapshots), stages=snapshots)


def totals(batch):
    result = trials.cost(batch, sum(s["accepted"] for s in batch))
    result.update(context_bytes=sum(s["context_bytes"] for s in batch),
                  peak_bytes=max(s["peak_bytes"] for s in batch))
    return result


def evaluate(root, tmp, phase):
    cases = list(schedule(phase))
    batch = root/"final"
    runs, lines = trials.review(batch, cases, tmp)
    products, by_task, groups = {}, {}, {}
    for case in cases:
        item = runs[case.key]
        arm, name, i = case.key.split("-")
        path = batch/"runs"/case.key
        if item["package"]:
            delivery = read(path/"delivery.zip")
            exam = GRADERS[case.source.parent.name]
            item["accepted"] = exam.check(name, case.source, case.request, delivery)
            require(products.setdefault(name, delivery) == delivery, "delivery drift")
            item.update(observe(lines[case.revision], case, path))
        else:
            item.update(accepted=False, context_bytes=0, peak_bytes=0, stages=[])
        groups.setdefault(arm, []).append(item)
        by_task.setdefault(name, {}).setdefault(arm, []).append(item)
    groups = {arm: totals(samples) for arm, samples in groups.items()}
    by_task = {k: {arm: totals(rows) for arm, rows in pair.items()} for k, pair in by_task.items()}
    for k, row in runs.items():
        if k.startswith("new-"):
            old = runs["old-"+k[4:]]
            require(row["calls"] == old["calls"] and
                    [s["node"] for s in row["stages"]] == [s["node"] for s in old["stages"]],
                    "unmatched execution")
    a, b = groups["old"], groups["new"]
    passed = a["good"] == b["good"] == len(cases)//2 and b["calls"] <= a["calls"]
    if phase == "final":
        passed = (passed and b["cpu_ms"] <= .95*a["cpu_ms"] and b["wall_ns"] <= 1.03*a["wall_ns"]
                  and 2*b["context_bytes"] <= a["context_bytes"])
    return dict(phase=phase, eligible=passed, totals=groups, by_task=by_task, runs=runs), products


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--phase", choices=("pilot", "final"))
    args = parser.parse_args()
    if args.pack and not args.phase:
        parser.error("packing needs one phase")
    for phase in ([args.phase] if args.phase else ["pilot", "final"]):
        trials.preserve(Path("records/e16")/phase, args.pack, schedule(phase),
                        lambda root, tmp: evaluate(root, tmp, phase))
