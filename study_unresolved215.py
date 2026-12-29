"""Is selecting between the offered consumers enough after the priority intervention?"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import bridge, composition, instruments, workshop
from cpe.studio.work import content
from study_outcome import receipts
from study_witness211 import compare


def collect():
    rows = {}
    sample = decode(read(Path("records/e215/priority.json")))
    for key,entry in sample.items():
        if entry["kind"]!="priority":
            continue
        era,k,s,_ = key.split("-")
        order,book,_ = receipts(Path("records")/era,"baseunit"+s,k)
        d = next((a for a in entry["proposed"] if a["text"]==entry["selected"]),book["attempts"][0])
        job = bridge.opportunity(order,d)
        if not job:
            rows[key] = dict(stop="no supplier")
            continue
        edits = composition.matches(job)
        require(edits and len(edits)==2,"changed offers")
        pair = [content(workshop.combine(d,job["target"],composition.render(job,e)),order) for e in edits]
        require(all(instruments.incident(order,p)["verdict"]=="Pass" for p in pair),"inadmissible")
        values = list(dict.fromkeys(x for ex in job["examples"] for x in ex["xs"]))
        probes = [compare(job,pair,v) for v in (values[:2],sorted(values)[:2])]
        rows[key] = dict(stop="public pair",edits=edits,pair=pair,probes=probes)
    return rows


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for label,row in rows.items():
        if "pair" not in row:
            continue
        era,k,s,_ = label.split("-")
        root = Path("records")/era
        order,_,_ = receipts(root,"baseunit"+s,k)
        bank = snapshot(private/era/"exam",decode(read(root/"results.json"))["criteria"])
        cases = decode(bank[k+".exam.json"])
        scores[label] = [len(outcomes(order,t,cases)) for t in row["pair"]]
    return scores


if __name__=="__main__":
    data = collect()
    if len(sys.argv)>1:
        require(data==decode(read(Path("records/e215/unresolved.json"))),"proposal drift")
        data = assess(data,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
