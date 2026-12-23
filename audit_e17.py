"""Independent product check, cost and comparison with benefit-per-unit sorting."""
import argparse
import csv
from fractions import Fraction
import io
from pathlib import Path
from zipfile import ZipFile

from bench_e17 import schedule
from cpe.plant import decode, read, require
import grade_e17 as exam
import order_trials as trials


def diagnosis(path, source):
    contract = decode(read(path/"g1.json"))["contract"]
    rows = list(csv.DictReader(io.StringIO(read(source).decode("utf-8-sig"))))
    key, cost, score = (contract[k] for k in ("key", "cost", "score"))
    preference = sorted(rows, key=lambda r: (-Fraction(int(r[score]), int(r[cost])), r[key]))
    with ZipFile(path/"delivery.zip") as z:
        output = list(csv.DictReader(io.StringIO(z.read("scenarios.csv").decode())))
    result = []
    for cap, summary in zip(contract["limits"], output, strict=True):
        budget, value = cap, 0
        for r in preference:
            if int(r[score]) and int(r[cost]) <= budget:
                budget -= int(r[cost])
                value += int(r[score])
        result.append(dict(limit=cap, greedy=value, optimum=int(summary["価値合計"])))
    events = [decode(line) for line in read(path/"events.jsonl").splitlines()]
    costs = {e["details"]["node"]: e["details"]["elapsed_ns"] for e in events
             if e["sender"] == "XRI" and e["event"] == "choose"}
    return dict(candidates=len(rows), comparison=result, solve_ns=costs)


def evaluate(root, tmp):
    batch = root/"final"
    runs, _ = trials.review(batch, schedule(), tmp)
    groups = {"old": [], "new": []}
    products = {}
    for case in schedule():
        arm, name = case.key.split("-")
        row = runs[case.key]
        groups[arm].append(row)
        path = batch/"runs"/case.key
        row["accepted"] = False
        if row["package"]:
            blob = read(path/"delivery.zip")
            row["accepted"] = exam.check(name, case.source, case.request, blob)
            row.update(diagnosis(path, case.source))
            require(products.setdefault(name, blob) == blob, "drift")
    eligible = all(r["accepted"] and r["wall_ns"] < 5_000_000_000 and r["calls"] <= 20
                   for r in groups["new"])
    totals = {arm: trials.cost(rows, sum(r["accepted"] for r in rows)) for arm, rows in groups.items()}
    return dict(runs=runs, totals=totals, eligible=eligible), products


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    trials.preserve(Path("records/e17"), parser.parse_args().pack, schedule(), evaluate)
