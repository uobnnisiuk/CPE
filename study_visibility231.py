"""Historical public ties on original trajectories. No inference or dispatch.

Run first without arguments. Pass the pinned public output and the root of
sealed batteries to repeat the public comparison before independent scoring.
Each decision applies to its own historical prefix. A veto could displace an
old success. Later pairs in that trajectory do not predict the altered run.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import crosscheck, resolution, runtime, salvage
from study_outcome import receipts

DECISIONS = ("advance","protect","mixed","same","unknown")


def opportunities(order, book, counts):
    seen = set()
    drafts = book["attempts"]
    for i,d in enumerate(drafts[1:],2):
        require(d["number"]==i and d["base"]==drafts[i-2]["selected"] and
                d["selected"] in (i,d["base"]), "retention drift")
        base = drafts[d["base"]-1]
        counts["comparisons"] += 1
        if not (salvage.observed(base) and salvage.observed(d)):
            counts["unobserved"] += 1
            continue
        if set(base["trace"]["passed"])!=set(d["trace"]["passed"]):
            counts["different_public"] += 1
            continue
        if base["text"]==d["text"]:
            counts["same_source"] += 1
            continue
        meter = Counter(samples=0, executions=0, repeated=0)

        def sample(job, source):
            require(job==order and source in (base["text"],d["text"]), "out of scope")
            result = crosscheck.sample(job,source)
            meter.update(samples=1, executions=result["executions"], repeated=int(source in seen))
            seen.add(source)
            return result

        result = resolution.compare(order,base,d,sample)
        decision = result["decision"]
        require(decision in DECISIONS, "unknown decision")
        adopted = d["selected"]==i
        veto = adopted and decision in ("protect","mixed")
        counts.update(meter)
        counts.update(pairs=1, vetoes=int(veto), potential_advance=int(not adopted and decision=="advance"))
        yield dict(step=i, base=d["base"], target=d["plan"]["target"], adopted=adopted,
                   veto=veto, meter=meter, comparison=result), (order,base["text"],d["text"])


def study():
    counts = {k:Counter(risk=0, skipped=0) for k in ("unit","alone")}
    groups = {k:Counter() for k in DECISIONS}
    rows, sources = {}, {}
    for n in range(190,231):
        root = Path("records")/f"e{n}"
        if not (root/"results.json").exists():
            continue
        data = decode(read(root/"results.json"))
        for kind,summary in counts.items():
            for block in "ab":
                mode = "base"+kind+block
                if mode not in data["arms"]:
                    continue
                archive = root/(mode+".zip")
                require(digest(read(archive))==data["archives"][mode], "archive drift")
                for key,grade in data["arms"][mode].items():
                    name = f"e{n}/{mode}/{key}"
                    order,book,calls = receipts(root,mode,key)
                    with ZipFile(archive) as z:
                        obj = decode(z.read(key+"/runs/job/objective.json"))
                    summary["inventory"] += 1
                    if not (order["kind"]=="library" and order.get("linkage")=="dag/1" and
                            obj["limits"]==runtime.allocation(mode) and obj["limits"]["calls"]==5 and
                            obj["installation"]==runtime.adapter(mode).profile and
                            obj["seed"]==runtime.OPERATING[mode][2] and book and calls):
                        summary["skipped"] += 1
                        continue
                    meters, pairs = Counter(), []
                    for p,item in opportunities(order,book,meters):
                        sources[name,p["step"]] = item
                        pairs.append(p)
                        groups[p["comparison"]["decision"]].update(
                            pairs=1,adopted=int(p["adopted"]),vetoes=int(p["veto"]),**p["meter"])
                    delivered = grade["file"] is not None
                    first = next((p["step"] for p in pairs if p["veto"]),None)
                    fits = grade["usage"]["tools"]+meters["samples"]<=obj["limits"]["tools"]
                    rows[name] = dict(old_delivered=delivered, first_veto=first, fits_old_tools=fits, pairs=pairs)
                    summary.update(meters)
                    summary.update(eligible=1, delivered=int(delivered), with_pair=int(bool(pairs)),
                                   deliveries_with_pair=int(delivered and bool(pairs)),
                                   change=int(first is not None), risk=int(delivered and first is not None),
                                   over_tool_budget=int(not fits))
    return dict(totals=counts, by_decision=groups, rows=rows),sources


def assess(public, sources, exams):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows, groups = {}, {d:Counter() for d in DECISIONS}
    for name,row in public["rows"].items():
        if not row["pairs"]:
            continue
        era,_,key = name.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(exams/era/"exam",pins)[key+".exam.json"])
        scores = {}
        rows[name] = []
        for p in row["pairs"]:
            order,old,new = sources[name,p["step"]]
            for text in (old,new):
                if text not in scores:
                    scores[text] = outcomes(order,text,cases)
            a,b = scores[old],scores[new]
            decision = p["comparison"]["decision"]
            r = dict(step=p["step"],base=p["base"],decision=decision,veto=p["veto"],
                     old=None if a is None else len(a),new=None if b is None else len(b))
            counts = groups[decision]
            counts["pairs"] += 1
            if None in (a,b):
                counts["unobserved"] += 1
            else:
                delta = len(b)-len(a)
                r.update(gained=len(b-a),lost=len(a-b),delta=delta)
                counts.update(gained=len(b-a),lost=len(a-b),gain=int(delta>0),loss=int(delta<0),
                              neutral=int(delta==0),swaps=int(delta==0 and a!=b),
                              veto_effect=-delta if p["veto"] else 0)
            rows[name].append(r)
    return dict(by_decision=groups,rows=rows)


if __name__=="__main__":
    report,sources = study()
    if sys.argv[1:]:
        pin,exams = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"unmatched public report")
        report = assess(report,sources,exams)
    sys.stdout.buffer.write(encode(report))
