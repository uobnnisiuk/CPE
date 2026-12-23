"""Compute full production costs, independent yields and the predeclared decision."""
from zipfile import ZipFile

from cpe.plant import decode, read, require, version
from results_e9 import measure_orders
from line_e10 import FINAL, PILOT
import grade_e9
import grade_e10

EXPERIMENTS = ("try-literal", "try-formula", "main-whole", "main-literal")


def pilot_pins():
    with ZipFile("records/e9/traces.zip") as z:
        grade = decode(z.read("candidate/grade.json"))
    hashes = {k: v["private_hash"] for k, v in grade.items()}
    require(version(hashes) == grade_e9.PINS, "known exam pins")
    return version({k: hashes[k] for k in PILOT})


def measure(root, key):
    stage, harness = key.split("-")
    if stage == "try":
        tasks, grader, pins, count = PILOT, grade_e9, pilot_pins(), 12
    else:
        tasks, grader, pins, count = FINAL, grade_e10, grade_e10.PINS, 24
    return measure_orders(root/key, ("q40", harness), tasks, grader.PUBLIC, pins,
                          grader.PUBLIC_HASHES, count)


def results(root):
    groups = {k: measure(root, k) for k in EXPERIMENTS}
    before, after = groups["main-whole"], groups["main-literal"]
    old, new = before["total"], after["total"]
    def good(group):
        return {k for k, v in group["runs"].items() if v["accepted"]}
    lost = sorted(good(before) - good(after))
    gained = sorted(good(after) - good(before))
    criteria = dict(no_escape=new["escapes"] == 0, conclusive=new["inconclusive"] == 0,
                    no_loss=not lost, throughput=new["good_per_hour"] >= old["good_per_hour"],
                    gain=new["accepted"] > old["accepted"] or
                         old["good_per_hour"] > 0 and new["good_per_hour"] >= 1.1*old["good_per_hour"])
    return dict(groups=groups, gained=gained, lost=lost, checks=criteria,
                numeric_pass=all(criteria.values()), regression="separate", operational="separate")
