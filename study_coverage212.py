"""Counterfactual proposal coverage from all historical unit drafts, not new selections."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import blocks, branching, bridge, composition, instruments, workshop
from cpe.studio.work import content
from study_history208 import PRIOR
from study_impact212 import opportunity
from study_relations205 import material

ERAS = {**PRIOR,208:3,209:1,210:1}
ROOT = Path("records/e212")


def offers(order,d):
    if d["screen"]["verdict"]=="Pass" or not d["units"]:
        return
    step = next(blocks.propose(order,d),None)
    if step and step[0]["retained"]:
        yield step
    job = bridge.opportunity(order,d)
    if not job or sum(len(r["xs"]) for r in job["examples"])>256:
        return
    for edit in composition.matches(job) or []:
        body = composition.render(job,edit)
        if body:
            yield edit,workshop.combine(d,job["target"],body)


def collect():
    rows,counts = {},Counter()
    for era,total in ERAS.items():
        for i in range(1,total+1):
            for s in ("a","b"):
                key = f"q{i}"
                order,drafts = material(era,key,s,None)
                label = f"e{era}-{key}-{s}"
                entries,seen = [],{}
                rows[label] = dict(order=version(order),drafts=entries,products=seen)
                for d in drafts:
                    status = opportunity(order,d)
                    counts[status] += 1
                    entry = dict(step=d["number"],source=version(d["text"]),selected=d["selected"],
                                 status=status,candidates=[])
                    entries.append(entry)
                    for edit,text in offers(order,d):
                        product = content(text,order)
                        ref = version(product)
                        if ref not in seen:
                            check = instruments.incident(order,product)
                            seen[ref] = dict(product=product,public=check["verdict"],
                                             checked=check["checked"],
                                             passed=branching.trace(order,check)["passed"])
                        entry["candidates"].append(dict(edit=edit,ref=ref))
    return dict(rows=rows,counts=dict(counts))


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for name,record in data["rows"].items():
        era,key,s = name.split("-")
        order,ds = material(int(era[1:]),key,s,None)
        bank = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        cases = decode(bank[key+".exam.json"])
        def score(text):
            correct = outcomes(order,text,cases)
            return None if correct is None else len(correct)
        total = sum(map(len,cases.values()))
        result = rows[name] = dict(cases=total,products={k:score(p["product"]) for k,p in record["products"].items()})
        if not ds:
            continue
        last = ds[-1]["selected"]
        result["normal"] = score(ds[last-1]["text"])
        for source,ids in (("during",sorted({d["selected"] for d in ds[:-1]})),
                           ("final",[last]),("all",range(1,len(ds)+1))):
            trials = {}
            for n in ids:
                opts = record["drafts"][n-1]["candidates"]
                if opts:
                    trials[str(n)] = [result["products"][o["ref"]] for o in opts]
            result[source] = dict(trials=trials,
                any=any(total in v for v in trials.values()),
                robust=any(set(v)=={total} for v in trials.values()))
    return rows


if __name__=="__main__":
    data = collect()
    if len(sys.argv)>1:
        require(data==decode(read(ROOT/"coverage.json")),"changed composition")
        data = assess(data,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
