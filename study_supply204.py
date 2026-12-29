"""Sealed unit runs, not new orders. Only published grades are read.

Historical unions bound reuse of witnessed successes, not possible new
behavior after a dependency change. Recombined products get public tests
only, after choosing the pairs and transfers without using independent grades.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import branching, instruments, interventions, pool
from cpe.studio.work import content
from study_capacity176 import trials
from study_outcome import receipts

ORDERS = {190:2,193:3,196:3,200:3,202:2,203:2}


def transfers(order,names,base,donor):
    """Both one-API substitutions. Neither parent has additional helpers here."""
    require(len(names)==2 and names==base["units"].keys()==donor["units"].keys(),
            "unexpected transfer layout")
    live = set(base["trace"]["passed"])
    rows = []
    for target in sorted(names):
        source = content(interventions.transfer(order,base,donor,{target}),order)
        # With just one changed definition both choices reconstruct a parent.
        same = next((d["number"] for d in (base,donor)
                     if all(d["units"][k]==(donor if k==target else base)["units"][k]
                            for k in names)),None)
        row = dict(target=target,same_definitions_as=same,product=digest(source.encode()))
        if same is None:
            screen = instruments.incident(order,source)
            require(screen["verdict"] in ("Pass","Fail"),"inconclusive public transfer")
            now = set(branching.trace(order,screen)["passed"])
            row.update(public=screen["verdict"],cases=sorted(now),added=sorted(now-live),
                       lost=sorted(live-now),improved=now>live)
        rows.append(row)
    return rows


def study(order,book,calls,record,totals):
    history,selected = trials(order,book,calls,record["grades"],[])
    drafts = book["attempts"]
    names = {a["name"] for a in order["api"]}
    cases = set(range(1,1+sum(len(a["tests"]) for a in order["api"])))
    require(order["linkage"]=="dag/1" and len(drafts)==len(calls) and drafts
            and bool(record["file"])==(record["usage"]["status"]=="Review"
                                       and history[selected-1]["passed"]),"incomplete unit run")
    seen,complete,rows = [],[],[]
    for i,(draft,call) in enumerate(zip(drafts,calls,strict=True)):
        trace = branching.trace(order,draft["screen"])
        require(trace==draft["trace"] and branching.files(draft["text"],trace["calls"])==draft["units"]
                and draft["calls"]==call["number"]==i+1 and call["state"]=="ok"
                and call["node"]==("retry" if i else "draft")
                and draft["plan"]["route"]==("isolateunit" if i else "direct"),"unit receipt drift")
        now = set(trace["passed"])
        done = pool.complete(draft)
        seen.append(now)
        complete.append(done)
        row = dict(step=i+1,selected=draft["selected"],cases=sorted(now),complete=sorted(done),
                   public=draft["screen"]["verdict"],passed=history[i]["passed"])
        rows.append(row)
        if not i:
            continue
        base = drafts[draft["base"]-1]
        prior = set(base["trace"]["passed"])
        new = done-pool.complete(base)
        gain,lost = now-prior,prior-now
        require(sorted(gain)==draft["added"] and sorted(lost)==draft["lost"],"public delta")
        target = draft["plan"]["target"]
        group = "full" if target=="all" else "local"
        dropped = draft["selected"]!=i+1
        stats = totals[group]
        row.update(base=base["number"],target=target,added=sorted(gain),lost=sorted(lost),
                   new_complete=sorted(new),layout=bool(draft["units"]))
        stats.update(dict(attempts=1,rejected=int(dropped),gain=int(bool(gain)),
                          rejected_gain=int(dropped and bool(gain)),new_complete=int(bool(new)),
                          rejected_new_complete=int(dropped and bool(new)),
                          no_layout=int(not draft["units"]),independent_pass=int(row["passed"])))
        if group=="local":
            require(target in names and target in base["units"],"unknown local target")
            users = names.intersection(branching.consequences(base["trace"]["calls"],[target]))-{target}
            row["other_consumers"] = sorted(users)
            bucket = totals["dependent" if users else "no_consumers"]
            changed = {k for k in base["units"].keys()|draft["units"].keys()
                       if draft["units"].get(k)!=base["units"].get(k)} if draft["units"] else set()
            bucket.update(dict(attempts=1,rejected=int(dropped),no_layout=int(not draft["units"]),
                function_reference=int(draft["screen"]["errors"]==["ValueError function reference"]),
                changed_outside=int(bool(changed-{target})),rejected_gain=int(dropped and bool(gain))))
        if dropped and gain:
            require(lost,"unexpected rejection without public loss")
            row["transfers"] = transfers(order,names,base,draft)
            tested = [t for t in row["transfers"] if "public" in t]
            totals["transfer"].update(dict(pairs=1,tested=len(tested),
                pairs_improved=int(any(t["improved"] for t in tested)),
                pairs_passed=int(any(t["public"]=="Pass" for t in tested))))
    failed = [i for i,observed in enumerate(seen) if observed!=cases]
    pairs = list(combinations(failed,2))
    cover = dict(case_union=sorted(set.union(*seen)),api_union=sorted(set.union(*complete)),
                 failed_pairs=len(pairs),cover_cases=sum(seen[i]|seen[j]==cases for i,j in pairs),
                 cover_apis=sum(complete[i]|complete[j]==names for i,j in pairs))
    never = not any(t["passed"] for t in history)
    totals["runs"].update(dict(runs=1,drafts=len(drafts),first_pass=int(history[0]["passed"]),
        delivered=int(bool(record["file"])),never_passed=int(never),failed_pairs=len(pairs),
        pairs_cover_cases=cover["cover_cases"],pairs_cover_apis=cover["cover_apis"],
        never_with_complete_api=int(never and bool(cover["api_union"])),
        never_cover_cases=int(never and set(cover["case_union"])==cases),
        never_cover_apis=int(never and set(cover["api_union"])==names)))
    return dict(cases=len(cases),apis=sorted(names),delivered=bool(record["file"]),
                coverage=cover,steps=rows)


def report():
    totals = {key:Counter() for key in ("runs","local","full","dependent","no_consumers","transfer")}
    runs,inputs = {},{}
    for era,size in ORDERS.items():
        root = Path("records")/f"e{era}"
        results = decode(read(root/"results.json"))
        for suffix in ("a","b"):
            mode = "baseunit"+suffix
            records = results["arms"][mode]
            require(digest(read(root/(mode+".zip")))==results["archives"][mode]
                    and records.keys()=={f"q{i+1}" for i in range(size)},"unit archive coverage")
            for key,record in sorted(records.items()):
                order,book,calls = receipts(root,mode,key)
                require(inputs.setdefault((era,key),version(order))==version(order),"order drift")
                runs[f"e{era}-{key}-{suffix}"] = study(order,book,calls,record,totals)
    return dict(orders=len(inputs),totals=totals,runs=runs)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
