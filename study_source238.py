"""Offline controls for the material available at a given prefix. Never dispatch."""
from pathlib import Path
import sys
from unittest.mock import patch

from cpe.plant import decode,encode,read,require,version
from cpe.studio import mapchain as m,salvage
from study_outcome import receipts
from study_origin237 import generic
from study_recovery230 import evaluate


def live(history):
    by_call = {}
    for d in history:
        by_call[d["calls"]] = history[:d["number"]]
    for slot,prefix in by_call.items():
        base = prefix[prefix[-1]["selected"]-1]
        if salvage.observed(base) and base["screen"]["verdict"]!="Pass":
            yield slot,prefix,base


def study(root):
    report,material = {},{}
    for key in decode(read(root/"production.json"))["orders"]:
        published,products,arms = {},{},{}
        report[key] = dict(arms=arms,proposals=published)
        for block in "ab":
            all_data = {}
            for method in ("unit","alone","reclaim"):
                name = "base"+method+block
                order,book,_ = receipts(root,name,key)
                require(order==decode(read(Path("examples")/root.name/(key+".json"))),"different order")
                all_data[method] = book["attempts"] if book else []
            jobs = m.aligned(order)
            for method,history in all_data.items():
                rows = []
                entry = arms["base"+method+block] = dict(rows=rows)
                if not jobs:
                    entry["skip"] = "unaligned"
                    continue
                taken = set()
                former = None
                for slot,prefix,base in live(history):
                    tests = {}
                    rows.append(dict(slot=slot,current=base["number"],controls=tests))

                    def probe(label,sources,recipient,terms=None):
                        if label in taken:
                            return
                        if terms is None:
                            terms = m.evidence(order,sources)
                        with patch.object(m,"evidence",return_value=terms):
                            log,choice = m.plan(order,recipient,prefix,jobs)
                        result = tests[label] = dict(used=recipient["number"],decision=log["decision"],
                            terms=log.get("terms"),sources=[d["number"] for d in sources],
                            edges=[d["consumer"]["state"] for d in log.get("directions",[])])
                        if not choice:
                            return
                        edit,text = choice
                        pin = version(text)
                        result.update(product=pin,retained=edit.get("retain"))
                        taken.add(label)
                        if pin not in products:
                            trial = evaluate(order,text)
                            products[pin] = text
                            published[pin] = dict(observed=salvage.observed(trial),
                                    public=trial["trace"]["passed"],source=text)
                    probe("history",prefix,base)
                    probe("active",[base],base)
                    if former is not None and former["text"]!=base["text"]:
                        probe("earlier recipient",prefix,former)
                    if former is None:
                        former = base
                    other = all_data["unit" if method=="alone" else "alone"]
                    if any(d["calls"]==slot for d in other):
                        probe("other method",[d for d in other if d["calls"]<=slot],base)
                    for small in (False,True):
                        probe("small" if small else "prose",[],base,generic(order,small))
                if not rows:
                    entry["skip"] = "no observed unfinished recipient"
        material[key] = (order,products)
    return report,material


def score(root,material,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    tests = snapshot(private,decode(read(root/"results.json"))["criteria"])
    scores = {}
    for key,(order,products) in material.items():
        row = scores[key] = {}
        for pin,text in products.items():
            hit = outcomes(order,text,decode(tests[key+".exam.json"]))
            row[pin] = None if hit is None else len(hit)
    return scores


if __name__=="__main__":
    root = Path("records/e239" if "--e239" in sys.argv else "records/e238")
    if "--e239" in sys.argv:
        sys.argv.remove("--e239")
    report,material = study(root)
    if sys.argv[1:]:
        require(read(root/"source.json")==encode(report),"unfrozen proposals")
        report = score(root,material,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(report))
