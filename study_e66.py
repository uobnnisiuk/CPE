"""Cross-trial accounting. Keep training, paired production and mechanism action separate."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from study_freedom import summarize


def study():
    arms = {}
    costs = Counter()
    cases = {}
    for era in ("e64","e65","e66"):
        root = Path("records",era)
        results = decode(read(root/"results.json"))
        lineage = decode(read(root/"lineage.json"))
        stats = summarize(root)
        require(stats==decode(read(root/"comparison.json")), "summary drift")
        for arm, total in stats["totals"].items():
            label = era+"/"+arm
            r = total["resources"]
            costs.update(r)
            costs.update(dict(jobs=total["n"],dispatches=total["delivered"]))
            arms[label] = dict(orders=total["n"], delivered=total["delivered"],
                               calls=r["calls"], tools=r["tools"], tokens=r["input_tokens"]+r["output_tokens"],
                               wall_ns=r["wall_ns"], cpu_ns=r["cpu_ns"], intervention=r["intervention"])
        votes = {g["product"] for arm in results["arms"].values()
                 for job in arm.values() for g in job["grades"].values() if g["votes"]}
        costs.update(dict(blind_products=len(votes), reviewer_decisions=len(votes)*2))
        if era=="e64":
            continue
        control, = set(stats["totals"])-{"bridge"}
        for key, group in stats["orders"].items():
            a,b = group[control],group["bridge"]
            require(a["limits"]==b["limits"],"budget mismatch")
            for item in (a,b):
                for k,v in item["used"].items():
                    require(v<=item["limits"][k],"excess "+k)
            traces = lineage[key]
            linked = traces["bridge"]
            x,y = a["delivered"],b["delivered"]
            cases[era+"/"+key] = dict(condition=control,matched=traces["matched_before"],
                  control=x,experiment=y,gain=y and not x,loss=x and not y,
                  assisted_revision=linked.get("changed"), outcome=linked["outcome"],
                  before=linked.get("prior_pass"), after=b["current"])
    return dict(arms=arms, unseen=cases, including_known=dict(costs))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study()))
