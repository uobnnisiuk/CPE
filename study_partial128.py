"""Cross-release accounting only, without treating cohorts as exchangeable."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require


def report():
    seen = set()
    production, comparisons = Counter(), Counter()
    fresh, references = Counter(), Counter()
    trajectory = {}
    for n in range(125,129):
        data = decode(read(Path(f"records/e{n}/modeling.json")))
        production.update(data["production"])
        comparisons.update(data["diagnostic"])
        for costs in data["transfer_costs"].values():
            fresh.update(costs)
        for sha,row in data["orders"].items():
            control = row["arms"]["carry"]
            proposal = row["arms"]["recompose" if n==128 else "composefacts"]
            repeated = row["reproduction"]
            require(control["initial"]==proposal["initial"],"first grade mismatch")
            if not repeated:
                require(sha not in seen,"duplicate transfer")
                seen.add(sha)
            key = row["cohort"]+"/"+row["key"]
            label = "known" if repeated else "new"
            references[label] += 1
            initial = bool(control["initial"])
            for name,arm in (("control",control),("proposal",proposal)):
                require(not arm["delivered"] or arm["selected"] in arm["qualified"],
                        "no accepted draft")
                if not repeated:
                    references[name+"_accepted_during_run"] += int(bool(arm["qualified"]))
                    references[name+"_shipped"] += int(arm["delivered"])
            if not repeated:
                references["initial"] += int(initial)
                references["lost"] += int(control["delivered"] and not proposal["delivered"])
                references["rescued"] += int(not initial and not control["delivered"] and proposal["delivered"])
            trajectory[key] = dict(sha256=sha,group=label,initial=initial,
                      control_passes=control["qualified"],proposal_passes=proposal["qualified"],
                      control_sent=control["delivered"],proposal_sent=proposal["delivered"],
                      paired=proposal.get("paired_drafts"))
    require(fresh["runs"]==2*references["new"] and fresh["shipped"]==
            references["control_shipped"]+references["proposal_shipped"],"transfer accounting")
    return dict(orders=trajectory,production=production,diagnostics=comparisons,
                new_production=fresh,counts=references)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
