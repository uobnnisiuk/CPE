"""Link a rejected proposal, each partial intervention and the actual next version.

Run after the campaign is sealed. No new generation or private cases.
"""
from itertools import zip_longest
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import interventions
from cpe.studio.lineage import Lineage
from cpe.studio.runtime import allocation
from cpe.studio.work import content
from study_outcome import receipts

ROOT = Path("records/e170")


def analyze(mode, key, grades):
    order, material, calls = receipts(ROOT,mode,key)
    if not material:
        return calls, None
    graph = Lineage(**material["trial_graph"])
    graph.check()
    book = material["attempts"]
    changes, retained = [], []
    active = None
    variants = iter(())
    used = set()
    for number,d in enumerate(book,1):
        require(d["number"]==number and d["base"]==active and d["selected"] in (number,active),
                "wrong base")
        require(grades["trial"+str(number)]["product"]==digest(d["text"].encode()),"draft drift")
        old = book[active-1] if active else None
        before = set(old["trace"]["passed"]) if old else set()
        after = set(d["trace"]["passed"])
        require(set(d["added"])==after-before and set(d["lost"])==before-after,"set drift")
        if d["plan"]["route"]=="partial":
            require(mode=="recombine" and old and changes,"unexpected partial")
            change = changes[-1]
            donor = book[change["donor"]-1]
            require(change["base"]==active and d["calls"]==donor["calls"] and
                    d["tools"]==book[number-2]["tools"]+1,"wrong origin")
            edit, text = next(variants)
            candidate = graph.get(d["candidate"])
            edge = graph.get(candidate["parents"][0])
            require(edge["kind"]=="intervention" and edge["value"]==dict(
                    base=old["candidate"],donor=donor["candidate"],recover=donor["added"],**edit)
                    and {old["decision"],donor["decision"]}<=set(edge["parents"])
                    and d["text"]==text,"unbound application")
            used.add(version(edge))
            observed = all(r["result"]!="unobserved" for r in d["trace"]["conditions"])
            brought = sorted(after.intersection(donor["added"]))
            selected = number==d["selected"]
            require(selected==bool(observed and d["units"] and after>before and brought),
                    "unjustified switch")
            change["trials"].append(dict(number=number,**edit,observed=observed,
                    passed=sorted(after),recovered=brought,selected=selected))
            if selected:
                retained.append(number)
        else:
            call = calls[d["calls"]-1]
            require(call["state"]=="ok" and content(call["response"]["text"],order)==d["text"],
                    "changed generated product")
            variants = iter(())
            if active and d["added"] and d["lost"]:
                require(d["selected"]==active,"mixed proposal displaced incumbent")
                changes.append(dict(base=active,donor=number,added=d["added"],lost=d["lost"],
                                    seed=call["seed"],trials=[]))
                variants = interventions.interventions(order,old,d,d["added"])
        active = d["selected"]
    require(used=={k for k,v in graph.nodes.items() if v["kind"]=="intervention"},"unused evidence")
    def point(cap):
        version_id = next((d["selected"] for d in reversed(book) if d["calls"]<=cap),None)
        if version_id is None:
            return None
        return dict(selected=version_id,passed=book[version_id-1]["trace"]["passed"],
                    independent=grades["trial"+str(version_id)]["passed"])
    return calls,dict(mixed=changes,retained=retained,at_five=point(5),final=point(len(calls)),
                      exercises=len(book),interventions=len(used))


def report():
    results = decode(read(ROOT/"results.json"))
    names = ["renewlong","recombine"]
    require(set(names)==results["arms"].keys() and allocation(names[0])==allocation(names[1]),
            "different settings")
    rows = {}
    for key in results["arms"][names[0]]:
        pair, streams = {},[]
        for mode in names:
            calls,pair[mode] = analyze(mode,key,results["arms"][mode][key]["grades"])
            streams.append(calls)
        matches = []
        for i,(a,b) in enumerate(zip_longest(*streams),1):
            match = dict(call=i,shared=bool(a and b))
            if a and b:
                match.update(seed_equal=a["seed"]==b["seed"],prompt_equal=a["message"]==b["message"],
                             output_equal=(a["state"]==b["state"]=="ok" and
                                           a["response"]["text"]==b["response"]["text"]))
            matches.append(match)
        rows[key] = dict(arms=pair,comparisons=matches)
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
