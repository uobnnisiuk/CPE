"""Cross-cohort accounting without interpreting different controllers as one arm."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from study_workshop import report


def overview():
    seen=set()
    for n in range(1,129):
        for p in (Path("examples")/f"e{n}").glob("*.json"):
            data=decode(read(p))
            if isinstance(data,dict) and "request" in data:
                seen.add(version(data))
    inventory,by_era,resources={}, {},Counter()
    for n in range(129,133):
        era=f"e{n}"
        root=Path("records")/era
        r=report(era)
        require(read(root/"workshop.json")==encode(r),"different cohort")
        resources.update(r["resources"])
        controls={}
        if n<=130:
            controls=decode(read(root/"matched-votes.json"))["estimates"]
        modes=decode(read(root/"campaign.json"))["modes"]
        counts=Counter()
        for key,row in r["orders"].items():
            h=version(decode(read(Path("examples")/era/(key+".json"))))
            require(h not in seen and row["same_first"],"unmatched or reused input")
            seen.add(h)
            arms=row["arms"]
            a,b=(arms[mode] for mode in modes)
            initial=a["initial"]
            require(type(initial) is bool and b["initial"] is initial,"different baseline")
            later=[m for m in modes if any(i>1 for i in arms[m]["qualified"])]
            sent=[m for m in modes if arms[m]["shipped"]]
            other=[k for k,d in controls.get(key,{}).items() if d["passed"]]
            inventory[era+"/"+key]=dict(input=h,initial=initial,qualified_after_first=later,
                                       delivered=sent,diagnostic_passes=other)
            counts.update(orders=1,initial_pass=int(initial),control=int(a["shipped"]),
                          proposal=int(b["shipped"]),new_pass=int(not initial and bool(later)),
                          diagnostic_only_after_failure=int(not initial and bool(other) and not later),
                          additional_delivery=int(not initial and not a["shipped"] and b["shipped"]))
        by_era[era]=dict(modes=modes,counts=counts)
    return dict(cohorts=by_era,orders=inventory,production_only=resources)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(overview()))
