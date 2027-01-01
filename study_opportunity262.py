"""Estimate displaced opportunities, without pretending to know unissued replies."""
from pathlib import Path
import sys
from cpe.plant import encode
from cpe.studio.interventions import focus, reductions, unresolved
from study_cause262 import panel
from study_outcome import receipts


def review():
    table = {}
    for n,k,b,_,_ in panel():
        o,m,calls = receipts(Path(f"records/e{n}"),"basereclaim"+b,k)
        drafts = m["attempts"] if m else []
        timeline = []
        for i in range(1,len(calls)):
            seen = [d for d in drafts if d["calls"]<=i]
            if not seen:
                continue
            d = seen[seen[-1]["selected"]-1]
            name = focus(o,d)
            if not name:
                continue
            next_plan = next((x["plan"] for x in drafts if x["calls"]==i+1),None)
            timeline.append(dict(slot=i+1,target=name,active=d["number"],
                            probe=bool(next(reductions(o,d,name),None)),
                            remake=unresolved(o,d,seen),actual=next_plan))
        table[f"e{n}{k}{b}"] = dict(timeline=timeline,
            public=bool(drafts and m["diagnostic"]["verdict"]=="Pass"))
    return table


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review()))
