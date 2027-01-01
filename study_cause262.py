"""First products only. Freeze public counterfactuals before independent scoring."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import instruments,interventions,workshop
from cpe.studio.work import content
from study_outcome import receipts


def panel():
    for n in range(234,262):
        root = Path(f"records/e{n}")
        if (root/"basereclaima.zip").is_file():
            for k in decode(read(root/"results.json"))["arms"]["basereclaima"]:
                for b in "ab":
                    o,m,_ = receipts(root,"basereclaim"+b,k)
                    yield n,k,b,o,m and m["attempts"][0]


def exercise():
    rows = {}
    for n,k,b,o,d in panel():
        key = f"e{n}{k}{b}"
        name = interventions.focus(o,d) if d else None
        row = rows[key] = dict(source=d and version(d["text"]),target=name,probes=[],
            reason=interventions.discrepancy(o,d,name) if name else None,
            before=d and d["trace"]["passed"])
        for edit,raw in interventions.reductions(o,d,name) if name else ():
            product = content(workshop.combine(d,name,content(raw,o)),o)
            check = instruments.incident(o,product)
            row["probes"].append(dict(edit=edit,product=product,public=check))
            if check["verdict"]=="Pass":
                break
    return rows


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for n,k,b,o,d in panel():
        key = f"e{n}{k}{b}"
        items = rows[key]["probes"]
        if not items:
            continue
        pins = decode(read(Path(f"records/e{n}/results.json")))["criteria"]
        cases = decode(snapshot(private/f"e{n}/exam",pins)[k+".exam.json"])
        base = outcomes(o,d["text"],cases)
        entries = []
        for item in items:
            hits = outcomes(o,item["product"],cases)
            entries.append(None if hits is None else dict(count=len(hits),gain=len(hits-base),
                                                            loss=len(base-hits)))
        scores[key] = dict(before=len(base),probes=entries)
    return scores


if __name__=="__main__":
    rows = exercise()
    sys.stdout.buffer.write(encode(score(rows,Path(sys.argv[1])) if sys.argv[1:] else rows))
