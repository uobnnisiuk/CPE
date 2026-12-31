"""Post-acceptance, researcher-specified connections on E241. No commissioning."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import instruments,linked_worker,pool,salvage
from cpe.studio.workshop import combine
from study_outcome import receipts

ROOT = Path("records/e241")
PAIRS = {"q1":("extra_prints","missing_prints",[[1,2,0,1],[1,2,1,0,1]]),
         "q2":("clip_numbers","artist_credits",[[7,7,3,1,7],[7,3,3,1,7]])}


def connect(key,d,target):
    if key=="q1":
        body = """def missing_prints(xs):
    if 0 not in xs:
        return xs.copy()
    i = xs.index(0)
    return extra_prints(xs[i+1:] + [0] + xs[:i])
"""
    else:
        header,tail = d["units"][target].split("\n",1)
        require(header.strip()=="def artist_credits(xs):","unexpected signature")
        body = header+"\n    xs = [xs[i-1] for i in clip_numbers(xs)]\n"+tail
    return combine(d,target,body)


def public():
    jobs = {}
    for key,(provider,target,inputs) in PAIRS.items():
        rows = jobs[key] = {}
        for mode in decode(read(ROOT/"campaign.json"))["modes"]:
            order,book,_ = receipts(ROOT,mode,key)
            drafts = book["attempts"]
            final = drafts[drafts[-1]["selected"]-1]
            require(salvage.observed(final) and final["text"]==book["current"],"invalid active")
            first = next((d for d in drafts if salvage.observed(d) and provider in pool.complete(d)),None)
            spec = dict(names=[a["name"] for a in order["api"]],probes=inputs)
            versions = rows[mode] = {}
            for where,d in (("final",final),("first_ready",first)):
                if not d:
                    continue
                alt = connect(key,d,target)
                result = instruments.incident(order,alt)
                measured = result["checked"]==sum(len(a["tests"]) for a in order["api"])
                versions[where] = dict(step=d["number"],origin=version(d["text"]),provider=provider,
                     ready=provider in pool.complete(d),target=target,product=version(alt),text=alt,
                     passed=result["checked"]-len(result.get("failures",[])) if measured else None,
                     spec=spec,prior=linked_worker.sample(d["text"],spec),
                     changed=linked_worker.sample(alt,spec) if measured else None)
    return jobs


def assess(jobs,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    results = {}
    for key,arms in jobs.items():
        tests = decode(bank[key+".exam.json"])
        rows = results[key] = {}
        for mode,versions in arms.items():
            order,book,_ = receipts(ROOT,mode,key)
            rows[mode] = {}
            for where,v in versions.items():
                initial = book["attempts"][v["step"]-1]["text"]
                require(version(initial)==v["origin"] and version(v["text"])==v["product"],"source drift")
                a = outcomes(order,initial,tests)
                b = outcomes(order,v["text"],tests) if v["passed"] is not None else None
                rows[mode][where] = (dict(prior=len(a),combined=len(b),gained=len(b-a),lost=len(a-b))
                                     if a is not None and b is not None else None)
    return results


if __name__=="__main__":
    data = public()
    if sys.argv[1:]:
        require(encode(data)==read(ROOT/"scope.json"),"unfrozen connections")
        data = assess(data,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
