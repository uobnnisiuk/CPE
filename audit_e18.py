"""Reconstruct the external handoff and require identical independently accepted outputs."""
import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from bench_e18 import cohort, handoff, pair, schedule
from cpe.plant import read, require
import grade_e18
import grade_e18b
import order_trials as trials

PHASES = ("first", "repeat", "confirm")


def equivalent(packages, reference):
    with ZipFile(BytesIO(reference)) as z:
        pending = {k: z.read(k) for k in z.namelist()}
    for blob in packages:
        with ZipFile(BytesIO(blob)) as z:
            for name in z.namelist():
                require(pending.pop(name) == z.read(name), "different product")
    require(not pending, "incomplete set")


def evaluate(root, tmp, phase):
    exam = grade_e18b if phase == "confirm" else grade_e18
    data, names, _, _ = cohort(phase)
    runs, _ = trials.review(root/"final", schedule(root, phase), tmp)
    products, main, cycles, repeated = {}, {}, {}, {}

    def ledger(key):
        return root/"final"/"runs"/key

    def grade(name, keys):
        if not all(runs[k]["package"] for k in keys):
            return False
        blobs = [read(ledger(k)/"delivery.zip") for k in keys]
        if len(blobs) == 1:
            exam.check(name, data/(name+".zip"), exam.ORDERS[name], blobs[0])
            products.setdefault(name, blobs[0])
        equivalent(blobs, products[name])
        return True

    for arm in ("old", "new"):
        totals = []
        for name in names:
            key = arm+"-"+name
            runs[key]["accepted"] = grade(name, [key])
            totals.append(runs[key])
        main[arm] = trials.cost(totals, sum(row["accepted"] for row in totals))
    for name in names:
        require(pair(data/(name+".zip")) == read(root/(name+".zip")), "pair drift")
        for cycle in range(2):
            key = f"{name}-{cycle}"
            require(handoff(ledger(key+"-pair"), name, data) == read(root/(key+".csv")),
                    "handoff drift")
    for arm, parts in (("all", ["all"]), ("split", ["pair", "select"])):
        batch = []
        passed = 0
        for name in names:
            for i in range(2):
                key = f"{name}-{i}"
                ids = [key+"-"+k for k in parts]
                ok = grade(name, ids)
                passed += ok
                group = [runs[k] for k in ids]
                batch.extend(group)
                cycles.setdefault(key, {})[arm] = trials.cost(group, int(ok))
        repeated[arm] = trials.cost(batch, passed)
    new, split = repeated["all"], repeated["split"]
    eligible = main["new"]["good"] == len(names) and all(
        row["calls"] <= 30 and row["wall_ns"] < 5_000_000_000
        for key, row in runs.items() if key.startswith("new-") or key.endswith("-all"))
    matched = new["good"] == split["good"] == 2*len(names)
    recommend = (matched and eligible and new["wall_ns"] <= .9*split["wall_ns"]
                 and new["cpu_ms"] <= split["cpu_ms"] and new["calls"] <= split["calls"])
    return dict(phase=phase, runs=runs, main=main, cycles=cycles, repeated=repeated,
                expanded=eligible, matched=matched, eligible=recommend), products


def preserve(phase, source=None):
    root = source or Path(".")
    cases = list(schedule(root, phase))
    extra = sorted({case.source for case in cases if case.source.parent == root})
    trials.preserve(Path("records/e18")/phase, source, cases,
                    lambda store, tmp: evaluate(store, tmp, phase), extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--phase", choices=PHASES)
    args = parser.parse_args()
    if args.pack and not args.phase:
        parser.error("specify a phase")
    for phase in ([args.phase] if args.phase else PHASES):
        preserve(phase, args.pack)
