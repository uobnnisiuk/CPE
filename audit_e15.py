"""Use fixed external product checks only after both production records are sealed."""
import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from bench_e15 import AFTER, DATA, INITIAL, PARTS, REPEAT, schedule
from cpe.plant import read, require
import grade_e15 as exam
import order_trials as trials


def join(blobs):
    """Only the evaluation office sees the union of individually delivered products."""
    out = BytesIO()
    seen = set()
    with ZipFile(out, "w") as target:
        for blob in blobs:
            with ZipFile(BytesIO(blob)) as product:
                name, = product.namelist()
                require(name not in seen, "duplicate product")
                seen.add(name)
                target.writestr(ZipInfo(name), product.read(name))
    return out.getvalue()


def evaluate(root, tmp, revision=AFTER):
    final = root/"final"
    runs, _ = trials.review(final, schedule(revision), tmp)
    products, main, repeated, cycles = {}, {}, {}, {}

    def deliver(name, keys):
        if not all(runs[k]["package"] for k in keys):
            return None
        blobs = [read(final/"runs"/k/"delivery.zip") for k in keys]
        package = blobs[0] if len(keys) == 1 else join(blobs)
        require(exam.check(name, DATA/(name+".zip"), exam.ORDERS[name], package), "incorrect product")
        return package

    for arm in ("old", "new"):
        batch = []
        for name in exam.ORDERS:
            key = arm+"-"+name
            result = deliver(name, [key])
            runs[key]["accepted"] = result is not None
            if result and arm == "new":
                products[name] = result
            batch.append(runs[key])
        main[arm] = trials.cost(batch, sum(row["accepted"] for row in batch))

    for group, labels in (("split", PARTS), ("all", ("all",))):
        batch = []
        passes = 0
        for i in range(4):
            for name in REPEAT:
                key = f"{name}-{i}"
                refs = [key+"-"+suffix for suffix in labels]
                package = deliver(name, refs)
                ok = package is not None
                passes += ok
                rows = [runs[k] for k in refs]
                batch.extend(rows)
                cycles.setdefault(key, {})[group] = trials.cost(rows, int(ok))
        repeated[group] = trials.cost(batch, passes)
    a, b = repeated["split"], repeated["all"]
    eligible = main["new"]["good"] == len(exam.ORDERS) == len(products)
    recommend = (eligible and a["good"] == b["good"] == 8 and
                 all(b[key] < a[key] for key in ("wall_ns", "cpu_ms", "calls")))
    return dict(eligible=eligible, recommend_joint=recommend, main=main,
                repeated=repeated, cycles=cycles, runs=runs), products


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    source = parser.parse_args().pack
    dest = Path("records/e15")
    trials.preserve(dest/"first", None, schedule(INITIAL), lambda root, tmp: evaluate(root, tmp, INITIAL))
    trials.preserve(dest, source, schedule(), evaluate)
    for task in exam.ORDERS:
        product = Path("products")/(task+".zip")
        require(read(dest/product) == read(dest/"first"/product), "changed after intake fix")
