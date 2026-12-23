"""Audit complete G1/G2/G3 and consumption using the installed revision of each run."""
import argparse
from pathlib import Path

from bench_e19 import schedule
from cpe.plant import decode, read, require
import grade_e17
import grade_e18
import grade_e18b
import grade_e19
import order_trials as trials

GRADERS = {g.PUBLIC: g for g in (grade_e17, grade_e18, grade_e18b, grade_e19)}


def total(rows):
    result = trials.cost(rows, sum(row["accepted"] for row in rows))
    result["solve_ns"] = sum(row["solve_ns"] for row in rows)
    result["solve_calls"] = sum(row["solve_calls"] for row in rows)
    return result


def evaluate(root, tmp, phase):
    cases = list(schedule(phase))
    batch = root/"final"
    runs, _ = trials.review(batch, cases, tmp)
    products, groups, by_task = {}, {}, {}
    for case in cases:
        arm, name, _ = case.key.split("-")
        path = batch/"runs"/case.key
        row = runs[case.key]
        groups.setdefault(arm, []).append(row)
        by_task.setdefault(name, {}).setdefault(arm, []).append(row)
        events = [decode(s) for s in read(path/"events.jsonl").splitlines()]
        elapsed = [e["details"]["elapsed_ns"] for e in events
                   if e["sender"] == "XRI" and e["event"] in {"choose", "collect", "frontier"}]
        row.update(solve_ns=sum(elapsed), solve_calls=len(elapsed), accepted=False)
        if row["package"]:
            blob = read(path/"delivery.zip")
            grader = GRADERS[case.source.parent.resolve()]
            row["accepted"] = grader.check(name, case.source, case.request, blob)
            require(products.setdefault(name, blob) == blob, "different packages")
            contract = decode(read(path/"g1.json"))["contract"]
            n = len(contract["limits"])
            shared = arm == "new" and n > 1
            require(row["method"] == ("shared" if shared else "base")
                    and len(elapsed) == (1 if shared else n+1), "unexpected plan cost")
            row["limits"] = n
    breakdown = {task: {arm: total(rows) for arm, rows in group.items()}
                 for task, group in by_task.items()}
    totals = {arm: total(rows) for arm, rows in groups.items()}
    a, b = totals["old"], totals["new"]
    eligible = a["good"] == b["good"] == len(cases)//2 and b["calls"] <= a["calls"]
    if phase == "final":
        eligible = (eligible and b["wall_ns"] <= .95*a["wall_ns"]
                    and b["cpu_ms"] <= .95*a["cpu_ms"] and b["solve_ns"] <= .8*a["solve_ns"])
    return dict(phase=phase, totals=totals, by_task=breakdown, runs=runs, eligible=eligible), products


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--phase", choices=("pilot", "final"))
    args = parser.parse_args()
    if args.pack and not args.phase:
        parser.error("specify a phase")
    for phase in ([args.phase] if args.phase else ["pilot", "final"]):
        trials.preserve(Path("records/e19")/phase, args.pack, schedule(phase),
                        lambda root, tmp: evaluate(root, tmp, phase))
