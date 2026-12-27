"""Read only sealed receipts. Do not pool unlike controller comparisons."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require


def study(start=137,stop=141,skip=None):
    totals, groups = {}, {}
    for n in range(start,stop):
        if n==skip:
            continue
        era = "e"+str(n)
        root = Path("records")/era
        experiment = decode(read(root/"realization.json"))
        grades = decode(read(root/"results.json"))
        names = decode(read(root/"campaign.json"))["modes"]
        require(set(names)==set(grades["arms"])==set(experiment["resources"]),"scope")
        separate = era in ("e167","e171","e173")
        if separate:
            expected = ["outcome","audiencefirst"] if era=="e167" else ["audiencefirst","deliveronly"]
            require(names==expected and all(
                grades["arms"][name].keys()==experiment["orders"].keys() for name in names),
                "first-draft comparison")
        orders = groups[era] = {}
        for key, row in experiment["orders"].items():
            require((separate or row["matched"]) and set(row["arms"])==set(names),"unmatched")
            initial = {name:row["arms"][name]["first"] for name in names}
            require(all(type(v) is bool for v in initial.values()),"no independent first grade")
            same_product = not separate or len({
                grades["arms"][name][key]["grades"]["first"]["product"] for name in names})==1
            require(not row["matched"] or same_product,"different initial products")
            if same_product:
                require(len(set(initial.values()))==1,"different initial assessment")
            shipped, passed = [], []
            for name in names:
                arm = row["arms"][name]
                first = initial[name]
                grade = grades["arms"][name][key]
                require(bool(grade["file"])==arm["delivered"]
                        and grade["grades"]["first"]["passed"] is first,"receipt drift")
                if arm["delivered"]:
                    shipped.append(name)
                if arm["passed"]:
                    passed.append(name)
                totals.setdefault(name,Counter()).update(
                    orders=1,initial=int(first),delivered=int(arm["delivered"]),
                    recovered=int(not first and arm["delivered"]),
                    lost=int(first and not arm["delivered"]),
                    missed=int(bool(arm["passed"]) and not arm["delivered"]))
            orders[key] = dict(first=initial if separate else initial[names[0]],
                               reached=passed,delivered=shipped)
        for name in names:
            totals[name].update(experiment["resources"][name])
    return dict(groups=groups,totals=totals)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(int,sys.argv[1:]))))
