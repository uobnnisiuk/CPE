"""Post-seal, known-only scope checks. Does the answer survive a change in reading?"""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import salvage
from cpe.studio import linked_worker
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts
from study_scope277 import PREPARE
from study_start276 import BASE, CONTRASTS, VIEWS

ROOT = Path("records/e278")


def ring(xs):
    # Connected components on the circle. No assumption on where scanning starts.
    n = len(xs)
    unvisited = {i for i,v in enumerate(xs) if not v}
    sizes = []
    while unvisited:
        todo = [unvisited.pop()]
        size = 0
        while todo:
            here = todo.pop()
            size += 1
            for j in ((here-1)%n,(here+1)%n):
                if j in unvisited:
                    unvisited.remove(j)
                    todo.append(j)
        sizes.append(size)
    numbers = [i+1 for i,v in enumerate(xs) if v and not (xs[i-1] and xs[(i+1)%n])]
    return sorted(sizes,reverse=True),numbers


def hands(xs):
    values,up = [],[]
    for index,hand in enumerate(xs,1):
        ranks = [(1,11) if x=="A" else (10,) if x in "TJQK" else (int(x),) for x in hand]
        totals = list(map(sum,product(*ranks)))
        best = max((v for v in totals if v<=21),default=min(totals))
        values.append(best)
        if best>min(totals):
            up.append(index)
    return values,up


def compare(o,text,tests):
    n, = {len(t) for t in tests.values()}
    hits = [0,0]
    first = [None,None]
    for i in range(0,n,96):
        batch = {k:v[i:i+96] for k,v in tests.items()}
        ok = outcomes(o,text,batch)
        require(ok is not None,"incomplete inspection")
        length = min(96,n-i)
        for j,k in enumerate(batch):
            for l,t in enumerate(batch[k]):
                if j*length+l+1 in ok:
                    hits[j] += 1
                elif first[j] is None:
                    first[j] = t
    return dict(body=version(text),inputs=n,passed=hits,first_failure=first)


def controls(era,text):
    if era=="e267":
        # The old body already computed the number of upgrades.
        head = "if total_with_aces_11 <= 21:"
        require(text.count(head)==1,"specific original only")
        return {"use_computed_quantity":text.replace(head,"if can_upgrade > 0:")}
    one = text.replace("def dark_stretches(xs):\n","def dark_stretches(xs):\n"+PREPARE)
    return {"read_lengths":one,"read_both":one.replace(
        "def check_lamps(xs):\n","def check_lamps(xs):\n"+PREPARE)}


def study():
    result = {}
    for era,key in CONTRASTS.items():
        o,book,_ = receipts(Path("records",era),BASE,key)
        rule = hands if era=="e267" else ring
        tests = {a["name"]:[] for a in o["api"]}
        for j,a in enumerate(o["api"]):
            require(all(rule(*t["args"])[j]==t["expected"] for t in a["tests"]),"public check")
        if era=="e267":
            domain = (["".join(h)] for n in range(1,4) for h in product("23456789TJQKA",repeat=n))
        else:
            domain = (list(h) for n in range(13) for h in product((0,1),repeat=n))
        for xs in domain:
            for k,answer in zip(tests,rule(xs),strict=True):
                tests[k].append(dict(args=[xs],expected=answer))
        text = book["attempts"][0]["text"]
        variants = dict(original=text,**controls(era,text))
        for mode in (BASE,*VIEWS):
            _,trial,_ = receipts(ROOT/era/mode if mode!=BASE else Path("records",era),mode,key)
            require(trial["attempts"][0]["text"]==text,"wrong assembly")
            observed = [d for d in trial["attempts"] if d["calls"]==4 and salvage.observed(d)]
            require(len(observed)<=1,"ambiguous version")
            variants[mode] = observed[0]["text"] if observed else None
        _,view,_ = receipts(ROOT/era/VIEWS[0],VIEWS[0],key)
        # Expose the observed adapter without the reports. Check the renamed
        # copy separately under the existing isolated contract.
        adapter = view["attempts"][1]["units"]["part_1"]
        probes = [["A76"],["A9"],["T8"]] if era=="e267" else [[0],[0,0],[0,1,0]]
        isolated = adapter.replace("def part_1(xs):","def prepare_input(xs):")
        values = linked_worker.sample(isolated,dict(names=["prepare_input"],probes=probes))
        require(values is not None,"unobserved return")
        result[era] = dict(adapter=dict(body=version(isolated),probes=probes,actual=values),
                           variants={k:compare(o,v,tests) if v else None for k,v in variants.items()})
    return result


def assess(private):
    scope = decode(read(ROOT/"scope.json"))
    result = {}
    for era,key in CONTRASTS.items():
        base = Path("records",era)
        o,b,_ = receipts(base,BASE,key)
        pins = decode(read(base/"results.json"))["criteria"]
        bank = decode(snapshot(private/era/"exam",pins)[key+".exam.json"])
        report = result[era] = {}
        for k,v in controls(era,b["attempts"][0]["text"]).items():
            require(version(v)==scope[era]["variants"][k]["body"],"different intervention")
            def hits(cases):
                ok = outcomes(o,v,cases)
                require(ok is not None,"incomplete")
                n = len(cases[o["api"][0]["name"]])
                first = sum(i<=n for i in ok)
                return [first,len(ok)-first]
            report[k] = dict(public=hits({a["name"]:a["tests"] for a in o["api"]}),
                             independent=hits(bank))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(Path(sys.argv[1])) if len(sys.argv)>1 else study()))
