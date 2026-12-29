"""Confirm actual provenance and intervene on the data used to produce the final report."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, salvage
from study_relations205 import material, selected
import study_bridge208 as shared


def report(root):
    return shared.report(root,style="block",keys=["q1"])


def details(order,d,plan,text):
    edit = plan["edit"]
    name,provider = edit["target"],edit["provider"]
    check = instruments.incident(order,text)
    view = branching.trace(order,check)
    installed = branching.files(text,view["calls"])
    if installed:
        require(provider in view["calls"][name]["uses"],"missing dependency")
        if edit["retained"]:
            kept = d["units"][name].replace("def "+name+"(","def "+provider+"(",1)
            require(installed[provider]==kept,"original calculation lost")
        else:
            require(installed[provider]==d["units"][provider],"upstream changed")
        require(all(installed[k]==v for k,v in d["units"].items() if k!=name),"unrelated change")
    # Overwrite the result; leave the call to avoid breaking the no-unused-helpers contract.
    marker = "    feed = "+provider+"(xs)\n"
    require(text.count(marker)==1,"unknown injection point")
    raw = text.replace(marker,marker+"    feed = xs\n")
    control = instruments.incident(order,raw)
    return dict(plan=plan,donor=version(d["text"]),preserved=bool(installed),
            original=d["trace"]["passed"],text=text,public=view["passed"],
            raw=raw,control=branching.trace(order,control)["passed"])


def prior():
    rows = {}
    for s in ("a","b"):
        order,book = material(209,"q1",s,None)
        for label,seq in (("second",book[:2]),("final",book)):
            active = selected(seq)
            entry = rows[s+"-"+label] = dict(held=active["number"],text=active["text"])
            choice = next(salvage.options(order,seq,block=True),None)
            if choice:
                plan,source = choice
                require(plan["edit"]["kind"]=="block","unexpected proposal")
                entry["trial"] = details(order,seq[plan["inputs"][0]-1],plan,source)
    return rows


def probe(root):
    records = {}
    for mode,b in report(root)["orders"]["q1"]["arms"].items():
        if not mode.startswith("baseblock"):
            continue
        order,book,_ = shared.receipts(root,mode,"q1")
        drafts = shared.materials(order,book)
        rows = records[mode] = []
        for item in b["binding"]["salvage"] or []:
            plan = item["plan"]
            if plan["edit"]["kind"]=="block":
                parent = drafts[plan["inputs"][0]-1]
                current = drafts[item["step"]-1]
                trial = details(order,parent,plan,current["text"])
                require(trial["public"]==item["cases"],"different replay")
                rows.append(dict(step=item["step"],trial=trial))
    return records


def score(root,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    result = {}
    for era,name,generate in ((209,"prior",prior),(210,"probe",lambda:probe(root))):
        data = decode(read(root/(name+".json")))
        require(data==generate(),"changed "+name)
        pin = decode(read(Path(f"records/e{era}/results.json")))["criteria"]
        cases = decode(snapshot(private/f"e{era}/exam",pin)["q1.exam.json"])
        order = decode(read(Path(f"examples/e{era}/q1.json")))
        def hits(text):
            ids = outcomes(order,text,cases)
            return len(ids) if ids is not None else None
        def test(r):
            return dict(actual=hits(r["text"]),control=hits(r["raw"]))
        if era==209:
            result[name] = {k:dict(held=hits(r["text"]),trial=test(r["trial"]) if "trial" in r else None)
                            for k,r in data.items()}
        else:
            result[name] = {k:[test(r["trial"]) for r in rows] for k,rows in data.items()}
    return result


if __name__=="__main__":
    mode,*args = sys.argv[1:]
    sys.stdout.buffer.write(encode(dict(report=report,probe=probe,prior=prior,score=score)[mode](*map(Path,args))))
