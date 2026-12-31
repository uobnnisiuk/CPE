"""Replay the recorded local prefix only. Freeze public comparisons before independent scoring."""
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import contextual, runtime
from study_preservation229 import replay, describe, receipts, sha
from study_reclaim233 import population
from study_workshop import ordered
from cpe.studio.lineage import Lineage


def cases():
    yield from population()
    for b in "ab":
        for key in ("q1","q2"):
            yield f"e234/baseunit{b}/{key}"


def run(raw,old,calls,mode,*,inspection="opportunity",action="transplant"):
    book,r = replay(raw,mode,calls)
    history = book["attempts"]
    extra = {action,"reclaim","reuse"}
    ordinary = [d for d in history if d["plan"]["route"] not in extra]
    prefix = [d for d in old["attempts"] if d["calls"]<=len(r["matched"])]
    for a,b in zip(ordinary,prefix,strict=True):
        require(all(a[k]==b[k] for k in ("text","calls","plan","screen")) and
                history[a["selected"]-1]["text"]==old["attempts"][b["selected"]-1]["text"],
                "different ordinary prefix")
    reviews,proposals = [],[]
    trial = 0
    for n in ordered(Lineage(**book["trial_graph"])):
        if n["kind"]=="retention":
            trial += 1
        if n["kind"] not in extra | {inspection}:
            continue
        plan = n["value"]
        require(plan["active"]==history[trial-1]["selected"] and
                all(1<=i<=trial and history[i-1]["decision"] in n["parents"]
                    for i in [plan["active"],*plan["inputs"]]),"unbound prefix")
        if n["kind"]==inspection:
            reviews.append(dict(plan,after=trial))
            continue
        d = history[trial]
        require(d["plan"]["route"]==n["kind"] and version(d["text"])==plan["product"]
                and d["number"]==trial+1,"unbound proposal")
        proposals.append(dict(plan,route=n["kind"],step=d["number"],calls=d["calls"],
                             public=d["trace"]["passed"],added=d["added"],lost=d["lost"],
                             selected=d["selected"]==d["number"]))
    r.update(terminal=describe(book),opportunities=reviews,proposals=proposals)
    return book,r


def study(cohort=cases,*,method="contextual",inspection="opportunity",action="transplant"):
    rows,material = {},{}
    totals = {k:Counter() for k in (("reclaim","immediate",method) if method=="contextual" else ("reclaim",method))}
    for name in cohort():
        era,mode,key = name.split("/")
        root = Path("records")/era
        data = decode(read(root/"results.json"))
        grade = data["arms"][mode][key]
        path = root/(mode+".zip")
        require(digest(read(path))==data["archives"][mode],"changed archive")
        order,old,calls = receipts(root,mode,key)
        with ZipFile(path) as z:
            raw = z.read(key+"/input.json")
            obj = decode(z.read(key+"/runs/job/objective.json"))
        delivered = bool(grade["file"])
        require(obj["mode"]==mode and old and calls and all(c["state"]=="ok" for c in calls)
                and sha(old["current"])==grade["grades"]["current"]["product"],"bad baseline")
        if delivered:
            product = read(root/"products"/mode/key/"runs/dispatch"/grade["file"])
            require(old["current"].encode()==product,"changed delivery")
        row = rows[name] = dict(prior=describe(old),delivered=delivered,arms={})
        target = "base"+method+mode[-1]
        for arm in (target,"basereclaim"+mode[-1]):
            require(obj["limits"]==runtime.allocation(arm) and obj["installation"]==
                    runtime.adapter(arm).profile and obj["seed"]==runtime.OPERATING[arm][2],
                    "different conditions")
        arms = {"reclaim":run(raw,old,calls,"basereclaim"+mode[-1]),
                method:run(raw,old,calls,target,action=action,inspection=inspection)}
        if method!="contextual":
            require(method!="reclaim","invalid comparison")
        elif any(o["decision"]=="defer" for o in arms["contextual"][1]["opportunities"]):
            with patch.object(contextual,"defer",return_value=False):
                arms["immediate"] = run(raw,old,calls,target)
        else:
            arms["immediate"] = arms["contextual"]
        for style,(book,r) in arms.items():
            row["arms"][style] = r
            c = totals[style]
            actions = [p for p in r["proposals"] if p["route"]==action]
            require(len(actions)<=1,"too many interventions")
            c.update(runs=1,earlier_deliveries=int(delivered),
                     same_delivery=int(delivered and book["current"]==old["current"]),
                     changed=int(book["current"]!=old["current"]),review=int(r["status"]=="Review"),
                     omitted=r["omitted"],tested=len(actions),used=sum(a["selected"] for a in actions),
                     scans=sum(o["decision"]!="defer" for o in r["opportunities"]),**r["costs"])
            if actions or book["current"]!=old["current"]:
                material[name,style] = (order,book,old,actions)
    return dict(rows=rows,totals=totals),material


def assess(material,exams):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for (name,style),(order,book,old,actions) in material.items():
        era,_,key = name.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        tests = decode(snapshot(exams/era/"exam",pins)[key+".exam.json"])
        scores = {}
        def measure(text):
            if text not in scores:
                scores[text] = outcomes(order,text,tests)
            return scores[text]
        def count(s):
            return len(s) if s is not None else None
        r = dict(total=sum(map(len,tests.values())),before=count(measure(old["current"])),
                 after=count(measure(book["current"])))
        for a in actions:
            trials = book["attempts"]
            def hit(i):
                return measure(trials[i-1]["text"])
            base = hit(a["active"])
            variant = hit(a["step"])
            earlier = [hit(i) for i in range(1,a["step"])]
            known = set().union(*(s for s in earlier if s is not None))
            r["change"] = dict(base=count(base),result=count(variant),
                    unobserved=earlier.count(None),union=len(known),
                    over_observed=None if variant is None else len(variant-known),
                    gain=None if variant is None else len(variant-base),
                    loss=None if variant is None else len(base-variant))
            if a["route"]=="transplant":
                require(a["active"]==a["inputs"][0],"different base")
                r["change"]["donor"] = count(hit(a["inputs"][1]))
            else:
                all_old = [measure(d["text"]) for d in old["attempts"]]
                original = set().union(*(s for s in all_old if s is not None))
                r["change"].update(original_union=len(original),original_unobserved=all_old.count(None),
                        original_best=max((len(s) for s in all_old if s is not None),default=None),
                        over_original=None if variant is None else len(variant-original))
        rows.setdefault(name,{})[style] = r
    return rows


if __name__=="__main__":
    report,material = study()
    if sys.argv[1:]:
        pin,root = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"unfrozen comparison")
        report = assess(material,root)
    sys.stdout.buffer.write(encode(report))
