"""What was recoverable from the actual outputs, without another model call?"""
from pathlib import Path
import sys
from cpe.plant import decode, encode, read, require, version
from cpe.studio import blocks, branching, instruments, interventions
from cross_capacity211 import origin
from study_block210 import details

ROOT = Path("records/e211")


def collect():
    rows = {}
    for kind in ("capacity","slot"):
        data = decode(read(ROOT/(kind+".json")))
        rows.update({k:v["call"]["product"] for k,v in data.items()})
    for n in (209,210):
        _,_,_,_,book,pos = origin(n)
        rows[f"{n}-base-direct"] = book[0]["text"]
        rows[f"{n}-base-local"] = book[pos]["text"]
    result = {}
    for k,text in sorted(rows.items()):
        order,*_ = origin(int(k[:3]))
        def inspect(product):
            check = instruments.incident(order,product)
            trace = branching.trace(order,check)
            return dict(text=product,trace=trace,screen=check,units=branching.files(product,trace["calls"]))
        d = inspect(text)
        r = result[k] = dict(start=version(text),public=d["trace"]["passed"])
        if d["screen"]["verdict"]=="Pass":
            r["stop"] = "complete"
            continue
        shortened = interventions.trim_unused(order,text,d["screen"])
        if shortened:
            d = inspect(shortened)
            r.update(trimmed=shortened,after=d["trace"]["passed"])
        if not d["units"] or d["screen"]["verdict"]=="Pass":
            r["stop"] = "unavailable" if not d["units"] else "complete"
            continue
        proposal = next(blocks.propose(order,d),None)
        if not proposal:
            r["stop"] = "no proposal"
            continue
        edit,product = proposal
        r.update(stop="tested",intervention=details(order,d,dict(edit=edit),product))
    return result


def assess(rows,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    result = {}
    for n in (209,210):
        order,*_ = origin(n)
        tests = snapshot(private/f"e{n}/exam",decode(read(Path(f"records/e{n}/results.json")))["criteria"])
        cases = decode(tests["q1.exam.json"])
        for k,r in rows.items():
            if not k.startswith(str(n)) or not ("trimmed" in r or "intervention" in r):
                continue
            sample = {}
            if "trimmed" in r:
                sample["trimmed"] = r["trimmed"]
            if "intervention" in r:
                sample.update({j:r["intervention"][j] for j in ("text","raw")})
            scores = {}
            for j,source in sample.items():
                hits = outcomes(order,source,cases)
                scores[j] = None if hits is None else len(hits)
            result[k] = scores
    return result


if __name__=="__main__":
    data = collect()
    if len(sys.argv)>1:
        require(data==decode(read(ROOT/"chain.json")),"intervention drift")
        data = assess(data,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
