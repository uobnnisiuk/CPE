"""Development workload for graph granularity. No evaluation cases."""
from pathlib import Path
import subprocess
import sys
import time

from cpe.orders.runtime import submit, verify
from cpe.plant import Plant, audit, decode, encode, read, require, save_new


def trial(plant, name, query, attachment):
    start = time.monotonic_ns()
    row = submit(plant, name, query, attachment)
    elapsed = time.monotonic_ns() - start
    path = plant.lookup(name)
    files = audit(path)
    row.update(name=name, wall_ns=elapsed, product=files.get("delivery.zip"))
    if row["status"] == "Delivered":
        row["verified"] = verify(path, attachment, query)["status"]
    return row


def setup(dest):
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    subprocess.run(["git", "diff", "--exit-code", rev, "--", "cpe", "pilot_e12.py"], check=True)
    dest.mkdir()
    return Plant(dest), rev


def main(dest):
    plant, revision = setup(dest)
    samples = []
    for case, count, metrics in (
        ("small", 12, "件数"),
        ("wide", 1000, "件数、作者の種類数、頁の合計、頁の最大値、頁の最小値、頁の最大値の件数、単価の合計、単価の最大値"),
    ):
        query = "棚別に" + metrics + "を集計してください。"
        src = dest/(case + ".csv")
        text = "棚,作者,頁,単価\n" + "".join(
            f"S{i%37},A{i%83},{i%23},{i%41}\n" for i in range(count))
        save_new(src, text.encode())
        for i in range(3):
            row = trial(plant, case+str(i), query, src)
            samples.append(row)
            print(row["name"], row["status"], row["reason"], row["calls"], round(row["wall_ns"]/1e6, 2))
    save_new(dest/"measure.json", encode(dict(revision=revision, samples=samples)))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
