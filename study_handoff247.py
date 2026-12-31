"""After closure. Reconstruct potential and actual jobs from each prefix."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import construct,salvage,shape
from study_handoff246 import decision
from study_outcome import receipts
from study_production243 import report

STYLES = ("baseunit","basealone","basereclaim","basehandoff")


def state(order,draft):
    if draft["screen"]["verdict"]=="Pass":
        return "public complete"
    if not salvage.observed(draft):
        return "unobserved"
    evidence = shape.handoff(order,draft)
    if not evidence:
        if any(c["result"].endswith(" raised=TypeError") for c in draft["trace"]["conditions"]):
            return "insufficient common evidence"
        return "no observed TypeError"
    return "eligible" if shape.prepare(order,draft,evidence) else "over context reserve"


def history(order,book,calls):
    rows = []
    if not book:
        return rows
    drafts = book["attempts"]
    for i,call in enumerate(calls):
        if not i or call["node"]!="retry":
            continue
        previous = [d for d in drafts if d["calls"]<=i]
        require(previous,"missing starting draft")
        active = drafts[previous[-1]["selected"]-1]
        task = construct.frontier(order,active)
        rows.append(dict(slot=i+1,active=active["number"],base=version(active["text"]),
                         requested=call["message"].get("start"),frontier=task and task[0],
                         evidence=state(order,active)))
    return rows


def study(root):
    data = decode(read(root/"production.json"))
    out = {}
    for key,job in data["orders"].items():
        out[key] = {}
        for suffix in "ab":
            first = []
            rows = {}
            for style in STYLES:
                mode = style+suffix
                order,book,calls = receipts(root,mode,key)
                row = job["arms"][mode]
                if calls:
                    first.append((calls[0]["message"],calls[0]["response"]["text"],calls[0]["seed"]))
                info = dict(prefixes=history(order,book,calls),observations=[],jobs=[])
                if book:
                    drafts = book["attempts"]
                    info["observations"] = [state(order,d) for d in drafts]
                    if style=="basehandoff":
                        info["jobs"] = decision(order,book,calls)
                        for work in info["jobs"]:
                            prefix, = [s for s in info["prefixes"] if s["slot"]==work["slot"]]
                            require(prefix["evidence"]=="eligible" and prefix["base"]==work["base"],
                                    "decision without evidence")
                            if work["proposal"]:
                                trial = row["trials"][work["proposal"]-1]
                                work.update(independent=trial["independent"],
                                            retained=row["selected"]==work["proposal"])
                rows[style] = info
            out[key][suffix] = dict(arms=rows,same_initial=len(first)==len(STYLES) and
                                    all(a==first[0] for a in first))
    return out


if __name__=="__main__":
    action,folder,*args = sys.argv[1:]
    root = Path(folder)
    require(action in ("audit","report"),"unknown study")
    result = study(root) if action=="audit" else report(root,*map(Path,args),styles=STYLES)
    sys.stdout.buffer.write(encode(result))
