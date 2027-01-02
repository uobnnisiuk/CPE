"""After closure only. Analyst-defined contrasts, never consulted by production."""
from itertools import permutations
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import linked_worker, salvage, shape
from cpe.studio.work import content
from studio_evidence import snapshot
from study_contract278 import contrast
from study_movement153 import outcomes
from study_outcome import receipts

ROOT = Path("records/e279")
CREST = """def crest_points(xs):
    starts = [i for i, value in enumerate(xs) if i == 0 or value != xs[i-1]]
    return [starts[j]+1 for j in range(1,len(starts)-1)
            if xs[starts[j-1]] < xs[starts[j]] > xs[starts[j+1]]]
"""
FILTER = """    skipped = set(contact_players(xs))
    xs = [v for i,v in enumerate(xs,1) if i not in skipped]
"""


def variants(key,order,book):
    held = book["attempts"][book["attempts"][-1]["selected"]-1]
    require(salvage.observed(held) and held["text"]==book["current"],"unobserved base")
    raw = held["text"]
    yield "held",raw
    if key=="q1":
        a,b = [x["name"] for x in order["api"]]
        require((a,b)==("climb_gains","crest_points"),"specific diagnostic only")
        graph = book["trial_graph"]["nodes"]
        duty, = [n["value"] for n in graph.values() if n["kind"]=="duty-result"
                 and n["value"]["slot"]==1]
        require(duty["target"]==a and duty["retained"] and duty["screen"]["verdict"]=="Pass",
                "no inspectable original")
        earlier = content(graph[duty["source"]]["value"]["source"],dict(order,api=order["api"][:1]))
        yield "restore",earlier+"\n"+held["units"][b]
        yield "positions",held["units"][a]+"\n"+CREST
        yield "together",earlier+"\n"+CREST
    else:
        require([x["name"] for x in order["api"]]==["digit_counts","contact_players"],
                "specific diagnostic only")
        preparation = "    return sorted(set(xs))"
        yield "printing",shape.attach(dict(order,api=order["api"][:1]),held,preparation)
        yield "both",shape.attach(order,held,preparation)
        head = "def digit_counts(xs):\n"
        require(raw.count(head)==1,"not the held code")
        yield "retain_input",raw.replace(head,head+FILTER)


def study(private=None):
    report = {}
    if private:
        prior = decode(read(ROOT/"scope.json"))
        exams = snapshot(private,decode(read(ROOT/"results.json"))["criteria"])
    for key in ("q1","q2"):
        o,book,_ = receipts(ROOT,"baseretunea",key)
        names = [a["name"] for a in o["api"]]
        probes = [[0,1,2,1],[0,2,2,1]] if key=="q1" else [[12,12],[12,21],[1],[2]]
        if private:
            bank = decode(exams[key+".exam.json"])
        else:
            bank = {a["name"]:a["tests"] for a in o["api"]}
        item = report[key] = {}
        if not private:
            item["directions"] = [contrast(o,a,b) for a,b in permutations(names)]
            item["inputs"] = probes
        for label,body in variants(key,o,book):
            if private:
                require(prior[key][label]["version"]==version(body),"diagnostic changed")
            hits = outcomes(o,body,bank)
            require(hits is not None,"not fully tested")
            n = len(bank[names[0]])
            first = sum(i<=n for i in hits)
            item[label] = dict(version=version(body),passed=[first,len(hits)-first])
            if not private:
                observed = linked_worker.sample(body,dict(names=names,probes=probes))
                require(observed is not None,"probe failed")
                item[label]["observed"] = observed
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
