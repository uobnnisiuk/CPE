"""Post-seal q1 diagnostic. Public list positions are scans only under this G1.

Replay exactly the original modules and public examples. No new input, guess
for a missing observation, private exam, composition, selection or shipment.
Ties for the hypothetical best reading go to the latest fully measured draft.
"""
from pathlib import Path
import sys

from cpe.generative.worker import exact
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import linked_worker
from study_outcome import receipts

ORDER = "2c10b92e62d622ece9b3a8ef3d8108fb02c4d3795ebffe34e2a99cd70ffe18e0"


def observed(message):
    # The worker's actual field is a repr truncated at 140 characters.
    _,sep,tail = message.partition(" actual=")
    if sep and len(tail)<140:
        try:
            value = decode(tail.encode())
        except ValueError:
            return None
        if type(value) is list and all(type(x) is int for x in value) and repr(value)==tail:
            return value


def align(order,draft):
    tests = [dict(name=a["name"],args=["xs"],uses=[],tests=a["tests"]) for a in order["api"]]
    n = sum(len(t["tests"]) for t in tests)
    require(draft["screen"]["checked"]==n,"not previously exercised")
    answer = linked_worker.inspect(draft["text"],tests,observe=True)
    require(exact(answer,draft["screen"]),"public screen drift")
    failures = dict(answer.get("failures",[]))
    values,stats,index = [],{},0
    for api in tests:
        rows,passed,exceptions = [],0,0
        for t in api["tests"]:
            index += 1
            xs,goal = t["args"][0],t["expected"]
            require(len(xs)==len(goal),"unaligned public contract")
            passed += index not in failures
            exceptions += " raised=" in failures.get(index,"")
            actual = observed(failures[index]) if index in failures else goal
            if actual is None or len(actual)!=len(xs):
                actual = [None]*len(xs)
            rows.extend(zip(actual,goal,strict=True))
        values.append(rows)
        hits = [i for i,(x,y) in enumerate(rows,1) if x==y]
        missing = sum(x is None for x,y in rows)
        stats[api["name"]] = dict(public=passed,positions=len(hits) if missing<len(rows) else None,
                                   matched=hits,missing=missing,exceptions=exceptions)
    require(sum(t["public"] for t in stats.values())==len(draft["trace"]["passed"]),"grade drift")
    counts = dict(measured=0,both_right=0,both_wrong=0,only_width_wrong=0,
                  only_margin_wrong=0,consistent=0,consistent_both_wrong=0)
    xs = [x for t in tests[0]["tests"] for x in t["args"][0]]
    groups = {k:dict(measured=0,consistent=0) for k in ("fits","requires_sampling")}
    for x,(w,p),(m,q) in zip(xs,*values,strict=True):
        require(1<=p<=96 and q==(96-p)//2,"public margin disagreement")
        if w is None or m is None:
            continue
        counts["measured"] += 1
        consistent = 1<=w<=96 and m==(96-w)//2
        group = groups["fits" if x<=96 else "requires_sampling"]
        group["measured"] += 1
        group["consistent"] += consistent
        counts["consistent"] += consistent
        counts["consistent_both_wrong"] += consistent and w!=p and m!=q
        k = (("both_right","only_margin_wrong"),("only_width_wrong","both_wrong"))
        counts[k[w!=p][m!=q]] += 1
    return dict(step=draft["number"],retained=draft["selected"],target=draft["plan"]["target"],
                source=version(draft["text"]),functions=stats,relation=counts,by_input=groups)


def report():
    root = Path("records/e236")
    archives = decode(read(root/"results.json"))["archives"]
    result = {}
    for mode in ("baseunita","baseunitb"):
        require(digest(read(root/(mode+".zip")))==archives[mode],"archive drift")
        order,book,_ = receipts(root,mode,"q1")
        require(version(order)==ORDER and "one integer per scan, in the same order" in order["request"],
                "unconfirmed positions")
        first,second = order["api"]
        require([a["args"] for a in first["tests"]]==[a["args"] for a in second["tests"]],
                "different inputs")
        rows = [align(order,d) for d in book["attempts"]]
        require(len(rows)==5,"trajectory drift")
        fields = list(rows[0]["functions"])
        def best(keys):
            ranks = [(sum(t["functions"][k]["positions"] for k in keys),t["step"]) for t in rows
                     if not any(t["functions"][k]["missing"] for k in keys)]
            if ranks:
                score,step = max(ranks)
                return dict(step=step,positions=score)
        result[mode] = dict(trials=rows,latest_best=best(fields),
                            by_function={k:best([k]) for k in fields})
    return dict(order=ORDER,inputs=len(first["tests"]),
                positions_per_function=sum(len(t["expected"]) for t in first["tests"]),arms=result)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
