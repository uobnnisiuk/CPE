"""Rebuild an IMP proposal and a QA-reviewed edition. Never install from this job."""
import argparse
from pathlib import Path
from time import monotonic_ns

from audit_e24 import ROOT, verified_runs
from bench_e24 import ORDERS
from cpe.experience import acquire
from cpe.plant import decode, encode, read, require, save_new, version

PRIORITY = {24: ("menu", "replan"), 25: ("reuse",)}


def sources(era, report, roots):
    for task in ORDERS[era].split():
        for mode in PRIORITY[era]:
            group = report["groups"][mode]
            row = group["runs"][task]
            if row["accepted"] and row["calls"] and (era == 24 or row["mixed"]):
                yield (ROOT/f"examples/e{era}/{task}.json", roots[mode]/"qa"/(task+".json"),
                       roots[mode]/"runs"/task, row, group["grading"])
                break


def process(era, write, held):
    require(not write or held is not None, "creating a proposal requires fresh independent scoring")
    dest = ROOT/f"records/e{era}/acquisition"
    parent = None if era == 24 else decode(read(ROOT/f"records/e{era-1}/acquisition/edition.json"))
    start = monotonic_ns()
    with verified_runs(era, held) as (report, roots):
        before = monotonic_ns()
        items = acquire(sources(era, report, roots), parent)
        elapsed = monotonic_ns()-before
    if write:
        dest.mkdir()
        save_new(dest/"cost.json", encode(dict(replay_and_scoring_ns=before-start,
                                               acquisition_ns=elapsed, inference_calls=0)))
    for kind, obj in zip(("proposal", "review", "edition"), items, strict=True):
        target = dest/(kind+".json")
        if write:
            save_new(target, encode(obj))
        require(read(target) == encode(obj), "changed "+kind)
    print("QA qualified", len(items[1]["qualified"]), "new recipes.",
          "Edition", items[-1]["epoch"], version(items[-1]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("era", type=int, choices=PRIORITY)
    p.add_argument("--write", action="store_true")
    p.add_argument("--held", type=Path)
    process(**vars(p.parse_args()))
