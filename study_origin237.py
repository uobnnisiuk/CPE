"""Post hoc public controls. Compare provenance, necessity and knowledge acquisition.

These interventions change only the available components. They never select a
production version. A matching fingerprint is required to inherit a measurement.
"""
from pathlib import Path
import re
import sys
from unittest.mock import patch

from cpe.plant import decode,encode,read,require,version
from cpe.studio import mapchain as m, salvage
from study_context235 import receipts
from study_recovery230 import evaluate


def generic(order,small=False):
    # A deliberately strong diagnostic. Allow more terms than the production cap.
    docs = [order["request"],*order["files"].values(),*(a["purpose"] for a in order["api"])]
    ns = {int(s) for doc in docs for s in re.findall(r"\b[1-9][0-9]{0,3}\b",doc)}
    if small:
        ns.update([1,2])
    require(len(ns)<=12,"too many document literals for assisted control")
    return {(k,v,r):dict(origin="generic") for k in m.OP for v in ["input",*sorted(ns)]
            for r in ([False] if k in ("+","*") else [False,True])}


def test(order,drafts,cache):
    jobs = m.aligned(order)
    require(jobs,"not a paired report")
    steps = []
    for i,d in enumerate(drafts,1):
        base = drafts[d["selected"]-1]
        if not salvage.observed(base) or base["screen"]["verdict"]=="Pass":
            continue
        history = drafts[:i]
        row = dict(step=i,active=base["number"],conditions={})
        steps.append(row)

        def probe(label,terms):
            with patch.object(m,"evidence",return_value=terms):
                reasons,choice = m.plan(order,base,history,jobs)
            checks = sum(r.get(field,{}).get("tested",0)
                         for r in reasons.get("directions",[])
                         for field in ("producer","consumer","alternative"))
            result = dict(terms=len(terms) if terms is not None else None,
                          decision=reasons["decision"],checks=checks)
            if choice:
                edit,text = choice
                key = version(text)
                if key not in cache:
                    trial = evaluate(order,text)
                    cache[key] = dict(public=trial["trace"]["passed"],observed=salvage.observed(trial))
                result["product"] = key
            row["conditions"][label] = result

        terms = m.evidence(order,history)
        probe("history",terms)
        probe("active",m.evidence(order,[base]))
        if terms:
            for change in ("rounding","orientation","order literal"):
                probe("without "+change,{k:x for k,x in terms.items() if change not in x["changes"]})
            probe("unchanged operands",{k:x for k,x in terms.items() if not x["changes"]})
        for api in order["api"]:
            # Restrict extraction to one unit, but leave the original recipient untouched.
            selected = [dict(h,text=h["units"].get(api["name"],"")) for h in history]
            probe("only "+api["name"],m.evidence(order,selected))
        if i==1:
            for allow in (False,True):
                probe("prose plus 1 and 2" if allow else "prose",generic(order,allow))
    return steps


def study():
    root = Path("records/e236")
    report = decode(read(Path("records/e237/known.json")))
    rows,cache = {},{}
    for suffix in "ab":
        name = "e236/baseunit"+suffix+"/q1"
        action, = report["rows"][name]["arms"]["composemap"]["proposals"]
        for method in ("unit","alone"):
            mode = "base"+method+suffix
            order,book,_ = receipts(root,mode,"q1")
            rows[mode] = test(order,book["attempts"],cache)
            if method=="unit":
                require(rows[mode][action["step"]-2]["conditions"]["history"]["product"]==action["product"],
                        "different proposal in original prefix")
    return dict(rows=rows,products=cache)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
