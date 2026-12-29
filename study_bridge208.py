"""Attribute each post-production edit to its input draft, separately from the incumbent."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, bridge, instruments, pool, projection, salvage, shape
from study_outcome import receipts
import study_join205 as paired


def materials(order,entry):
    rows = []
    for d in entry["attempts"] if entry else []:
        units = branching.files(d["text"],d["trace"]["calls"])
        require(units==d["units"],"source ranges")
        rows.append(dict(d,units=units))
    return rows


def inspect(order,d):
    if not salvage.observed(d):
        return dict(opportunity="unobserved")
    base = dict(ready=sorted(pool.complete(d)),shape=bool(shape.flatten(order,d)))
    if d["screen"]["verdict"]=="Pass":
        return dict(base,opportunity="already complete")
    job = bridge.opportunity(order,d)
    if not job:
        return dict(base,opportunity="no alignment")
    proposal = projection.match(job)
    return dict(base,provider=job["provider"],target=job["target"],
                opportunity="no rule" if not proposal else "unique" if proposal["ties"]==1 else "tied",
                matches=proposal["ties"] if proposal else 0)


def report(root,style="bridge",keys=("q1","q2","q3")):
    data = paired.baseline.report(root,styles=("unit",style),
        modes=["baseunita","base"+style+"a","base"+style+"b","baseunitb"],
        keys=list(keys),pairs=(("unit",style),),bind=paired.binding)
    for key,order in data["orders"].items():
        for suffix,seed in paired.baseline.SEEDS.items():
            unit,b = (order["arms"][m+suffix] for m in ("baseunit","base"+style))
            delta = paired.contrast(unit,b)
            order["pairs"][str(seed)]["unit-"+style].update(delta)
            spec,book,_ = receipts(root,"base"+style+suffix,key)
            drafts = materials(spec,book)
            if not drafts:
                continue
            n = len(b["binding"]["prefix"])
            prefix = drafts[:n]
            active = prefix[prefix[-1]["selected"]-1]
            b["prefix_diagnosis"] = dict(active=active["number"],initial=inspect(spec,prefix[0]),
                stopped=active["screen"]["verdict"]=="Pass")
            if active["screen"]["verdict"]!="Pass":
                b["prefix_diagnosis"].update(before=[inspect(spec,d) for d in prefix],
                    first_option=next((p for p,_ in salvage.options(spec,prefix,bridge=style=="bridge",span=style=="span",block=style=="block")),None))
            for row in b["binding"]["salvage"]:
                plan = row["plan"]
                new = drafts[row["step"]-1]
                parent = drafts[plan["inputs"][0]-1]
                held = drafts[plan["active"]-1]
                def changed(old):
                    if not new["units"] or not old["units"]:
                        return None
                    return sorted(k for k in old["units"].keys() | new["units"].keys()
                                  if old["units"].get(k)!=new["units"].get(k))
                edit = plan["edit"]
                row.update(parent_is_held=parent==held,against_parent=changed(parent),
                           against_active=changed(held))
                if edit["kind"] in ("shape","filter","interval") and new["units"]:
                    target,provider = edit["target"],edit["provider"]
                    require(changed(parent)==[target] and
                            provider in new["trace"]["calls"][target]["uses"] and
                            parent["units"][provider]==new["units"][provider],"supplier changed")
                    row.update(provider_code=version(new["units"][provider]))
    return data


def probe(root):
    """Counterfactual only. For every new filter, zero its upstream feed without changing it."""
    rows = {}
    for key,order in report(root)["orders"].items():
        for m,b in order["arms"].items():
            if not m.startswith("basebridge"):
                continue
            spec,book,_ = receipts(root,m,key)
            drafts = materials(spec,book)
            tests = rows[key+"-"+m] = []
            for row in b["binding"]["salvage"] or []:
                edit = row["plan"]["edit"]
                if edit["kind"]!="filter":
                    continue
                product = drafts[row["step"]-1]["text"]
                use = "    history = "+edit["provider"]+"(xs)\n"
                require(product.count(use)==1,"ambiguous intervention")
                blank = product.replace(use,"    history = [0]*len(xs)\n")
                check = instruments.incident(spec,blank)
                tests.append(dict(step=row["step"],source=version(product),blank=blank,
                                  before=row["cases"],after=branching.trace(spec,check)["passed"],
                                  public=check["verdict"]))
    return rows


def score(root,exam):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    data = decode(read(root/"probe.json"))
    require(data==probe(root),"changed intervention")
    bank = snapshot(exam,decode(read(root/"results.json"))["criteria"])
    rows = {}
    for label,examples in data.items():
        key,mode = label.split("-")
        order,book,_ = receipts(root,mode,key)
        tests = decode(bank[key+".exam.json"])
        def hits(text):
            found = outcomes(order,text,tests)
            return None if found is None else len(found)
        rows[label] = [dict(step=r["step"],actual=hits(book["attempts"][r["step"]-1]["text"]),
                            blank=hits(r["blank"])) for r in examples]
    return rows


if __name__=="__main__":
    mode,*args = sys.argv[1:]
    sys.stdout.buffer.write(encode(dict(report=report,probe=probe,score=score)[mode](*map(Path,args))))
