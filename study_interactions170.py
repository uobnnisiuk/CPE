"""Additional public exercises only, after sealing. No selection or production use."""
from itertools import combinations, islice
from pathlib import Path
import sys

from cpe.plant import Halt, decode, digest, encode, read, require
from cpe.studio import branching, instruments, interventions
from cpe.studio.work import content
from study_outcome import receipts


def pairs(base, donor, units):
    for unit in units:
        a,b = [d["units"][unit].splitlines(keepends=True) for d in (base,donor)]
        for left,right in combinations(dict.fromkeys(interventions.edits(a,b)),2):
            x,y = sorted((left,right))
            if x[1]>y[0] or x[3]>y[2] or x[0]==y[0] or x[2]==y[2]:
                continue
            def apply(*spans):
                body = a.copy()
                for i,j,p,q in reversed(spans):
                    body[i:j] = b[p:q]
                return "\n".join("".join(body) if k==unit else base["units"][k]
                                 for k in sorted(base["units"]))
            yield unit, x, y, (apply(x),apply(y),apply(x,y))


def diagnose(order,base,donor,actual):
    required,extra = set(base["trace"]["passed"]),set(donor["added"])
    pool = {}

    def observe(raw):
        try:
            text = content(raw,order)
        except Halt as err:
            require(str(err)=="unusable draft","unexpected refusal")
            return None
        key = digest(text.encode())
        if key not in pool:
            trace = branching.trace(order,instruments.incident(order,text))
            seen = all(r["result"]!="unobserved" for r in trace["conditions"])
            now = set(trace["passed"])
            pool[key] = dict(passed=sorted(now) if seen else None,
                             recovered=bool(now>=required and extra & now) if seen else None)
        return key

    single,tests = [],[]
    for edit,text in interventions.interventions(order,base,donor,extra):
        key = observe(text)
        i = len(single)
        if i<len(actual):
            item = actual[i]
            require(item["text"]==text and item["plan"]["route"]=="partial" and
                    item["base"]==base["number"] and
                    bool(pool[key]["recovered"])==(item["number"]==item["selected"]),
                    "off-policy observation")
        single.append(dict(**edit,source=key,tried=i<len(actual)))
    require(len(single)>=len(actual),"unlinked trials")
    units = sorted({r["name"] for r in donor["trace"]["conditions"] if r["id"] in extra})
    for unit,x,y,texts in islice(pairs(base,donor,units),16):
        keys = list(map(observe,texts))
        flags = [pool[k]["recovered"] if k else None for k in keys]
        tests.append(dict(unit=unit,x=x,y=y,first_second_both=keys,
                          only_joint=flags==[False,False,True] if None not in flags else None))
    return dict(base=base["number"],donor=donor["number"],required=sorted(required),
                added=sorted(extra),individual=single,pairs=tests,outcomes=pool)


def report():
    root = Path("records/e170")
    ledger = decode(read(root/"application.json"))
    result = {}
    for key,entry in ledger.items():
        order,book,_ = receipts(root,"recombine",key)
        records = result[key] = []
        if book:
            drafts = book["attempts"]
            for row in entry["arms"]["recombine"]["mixed"]:
                if row["trials"]:
                    records.append(diagnose(order,drafts[row["base"]-1],drafts[row["donor"]-1],
                                            [drafts[r["number"]-1] for r in row["trials"]]))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
