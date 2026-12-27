"""Distinguish matched blind restarts from calls with evidence, on the actual seeds."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from study_outcome import receipts


def patterns(attempts):
    # Public displays may be abbreviated. Matching them is weaker than semantic equivalence.
    groups, unknown = {}, []
    for d in attempts:
        view = tuple(r["result"] for r in d["trace"]["conditions"])
        if "unobserved" in view:
            unknown.append(d["number"])
        else:
            groups.setdefault(view,[]).append(d["number"])
    return dict(unobserved=unknown, equal_displays=list(groups.values()))


def study():
    root = Path("records/e169")
    records = decode(read(root/"learning.json"))
    result = {}
    for key,pair in records.items():
        control = receipts(root,"renewlong",key)
        treatment = receipts(root,"comparelong",key)
        require(control[0]==treatment[0],"order drift")
        evidence = {x["seed"]:x for x in pair["arms"]["comparelong"]["comparisons"]}
        receipts_by_seed = []
        left,right = (row[1]["attempts"] for row in (control,treatment))
        for i,(a,b) in enumerate(zip(control[2],treatment[2],strict=True),1):
            x,y = left[i-1],right[i-1]
            require(a["seed"]==b["seed"] and a["maximum"]==b["maximum"]
                    and x["calls"]==y["calls"]==i and x["number"]==y["number"]==i,
                    "creation not matched to call")
            same = a["message"]==b["message"]
            packet = evidence.get(b["seed"])
            require(same==(not packet),"unexpected other prompt change")
            row = dict(call=i,seed=b["seed"],same_instruction=same,same_product=x["text"]==y["text"],
                       selected=[x["selected"],y["selected"]])
            if packet:
                draft = right[packet["draft"]-1]
                require(packet["next"]==i and draft["selected"]==y["base"],"wrong selection")
                before = pair["arms"]["comparelong"]["trials"][packet["draft"]-1]
                gains = set(before["delta"]["gain"])
                lost = set(before["delta"]["loss"])
                row.update(shown=draft["number"],rejected=packet["rejected"],
                           shown_gain=sorted(gains & set(packet["visible"])),
                           shown_loss=sorted(lost & set(packet["visible"])),
                           proposed_again=sorted(gains & set(y["trace"]["passed"])),
                           adopted_after=sorted(gains & set(right[y["selected"]-1]["trace"]["passed"])))
            receipts_by_seed.append(row)
        result[key] = dict(calls=receipts_by_seed, renewlong=patterns(left), comparelong=patterns(right))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
