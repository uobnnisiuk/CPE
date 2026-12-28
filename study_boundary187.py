"""Retrospective only. Wider public input domains, never used by production."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cross_clauses187 import compare
from studio_evidence import snapshot
from study_space186 import flags, metrics
from study_outcome import receipts
from study_workshop import Lineage, ordered

ROOT = Path("records/e187")


def study(exam):
    grades = decode(read(ROOT/"results.json"))
    tests = snapshot(exam,grades["criteria"])
    report = {}
    # Researcher-defined ranges from the published materials after the campaign.
    for key,ranges in [("n1",[(1,7)]*3), ("n2",[(4,9),(2,7),(1,12)])]:
        grid = [list(range(lo,hi+1)) for lo,hi in ranges]
        points = list(map(list,product(*grid)))
        checks = {}
        group = report[key] = dict(size=len(points),checks=checks)
        for arm in grades["arms"]:
            order,data,_ = receipts(ROOT,arm,key)
            accepted = {tuple(row[f] for f in order["fields"])
                        for row in decode(tests[key+".exam.json"])}
            require(accepted.issubset(set(map(tuple,points))),"incomplete diagnostic")
            for node in ordered(Lineage(**data["trial_graph"])):
                if node["kind"]=="use-test":
                    files = node["value"]["files"]
                    code = version(files)
                    if code not in checks:
                        checks[code] = metrics(points,flags(files,False,points),accepted)
                        checks[code]["sources"] = []
                    checks[code]["sources"].append(arm)
                if node["kind"]=="clauses":
                    group["additional_and_joint"] = compare(order,node["value"]["audit"],
                                                             files,grid,accepted)
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
