"""Recheck four independently pinned tables and the measured selection decision."""
import argparse
from pathlib import Path

from audit_e12 import CASES
from bench_e14 import DATA, VERSIONS, schedule
from cpe.plant import decode, digest, read, require
import grade_e14 as exam
import order_trials as trials


def pilot_files(source):
    for arm in VERSIONS:
        root = source/"pilot"/arm
        yield root/"measure.json"
        for key in CASES:
            yield root/(key+".csv")
            for i in range(3):
                yield from trials.ledger_files(root/"runs"/(key+str(i)))


def saving(old, new):
    return (new["cpu_ms"] < old["cpu_ms"] and new["calls"] < old["calls"]
            and new["wall_ns"] < old["wall_ns"])


def audit(root, tmp):
    runs, lines = trials.review(root/"final", schedule(), tmp)
    pilot, pilot_products, totals, by_task, products = {}, {}, {}, {}, {}
    for arm, rev in VERSIONS.items():
        folder = root/"pilot"/arm
        data = decode(read(folder/"measure.json"))
        names = [t + str(i) for t in CASES for i in range(3)]
        require(data["revision"] == rev and [s["name"] for s in data["samples"]] == names,
                "pilot design")
        tests = []
        for row in data["samples"]:
            key = row["name"]
            task = key[:-1]
            query, pin = CASES[task]
            src = folder/(task+".csv")
            require(digest(read(src)) == pin, "pilot input")
            path = folder/"runs"/key
            item = trials.inspect(lines[rev], path, src, "棚別に"+query+"を集計してください。", row["wall_ns"])
            require(row == dict(decode(read(path/"summary.json")), name=key, wall_ns=row["wall_ns"],
                                verified="Verified", product=item["package"])
                    and item["package"] == pilot_products.setdefault(key, item["package"]), "pilot drift")
            tests.append(item)
        pilot[arm] = trials.cost(tests, len(tests))
        batch = []
        for name, query in exam.ORDERS.items():
            matched = []
            for i in range(4):
                key = f"{arm}-{name}-{i}"
                item = runs[key]
                if item["package"]:
                    delivery = read(root/"final"/"runs"/key/"delivery.zip")
                    item["accepted"] = exam.check(name, DATA/(name+".csv"), query, delivery)
                    require(delivery == products.setdefault(name, delivery), "not identical")
                else:
                    item["accepted"] = False
                matched.append(item)
            batch.extend(matched)
            by_task.setdefault(name, {})[arm] = trials.cost(matched, sum(s["accepted"] for s in matched))
        totals[arm] = trials.cost(batch, sum(s["accepted"] for s in batch))
    old, new = totals["old"], totals["new"]
    passed = (saving(pilot["old"], pilot["new"]) and saving(old, new)
              and new["wall_ns"]*10 <= old["wall_ns"]*9 and old["good"] == new["good"] == 16)
    return dict(eligible=passed, pilot=pilot, totals=totals, by_task=by_task, runs=runs), products


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    source = parser.parse_args().pack
    trials.preserve(Path("records/e14"), source, schedule(), audit, pilot_files(source) if source else ())
