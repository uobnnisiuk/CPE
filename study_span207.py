"""After selecting on public data. Isolate time horizon and check the bound of the new caller."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import instruments, linked_worker, projection, workshop
from cpe.studio.work import content
from study_relations205 import material


def samples(order,text,inputs):
    names = [a["name"] for a in order["api"]]
    passed = instruments.incident(order,text)
    require(passed["verdict"]=="Pass","diagnostic product must pass the original examples")
    rows = []
    for i in range(0,len(inputs),8):
        group = inputs[i:i+8]
        observed = linked_worker.sample(text,dict(names=names,probes=group))
        require(observed and len(observed)==len(group),"incomplete observation")
        rows.extend(observed)
    return rows


def check():
    base = decode(read(Path("records/e207/plans.json")))
    output = {}
    # Public carousel range. Check every position and increment, including zero.
    for suffix in ("a","b"):
        name = "e206-q1-"+suffix
        order,_ = material(206,"q1",suffix,None)
        source = base[name]["filter"]["text"]
        inputs = [[p-1,c] for p in range(1,9) for c in range(-7,8)]
        hits = dict(tray_log=0,bell_commands=0)
        for (d,c),row in zip(inputs,samples(order,source,inputs),strict=True):
            hits["tray_log"] += encode(row["tray_log"])==encode([d+1,(d+c)%8+1])
            hits["bell_commands"] += encode(row["bell_commands"])==encode([2] if d+c>=8 else [])
        output[name] = dict(pairs=len(inputs),hits=hits,product=version(source))
    name = "e205-q3-b"
    order,book = material(205,"q3","b",None)
    row = base[name]["filter"]
    edit = row["edit"]
    require(edit["ties"]==2 and "prior" in edit["emit"],"different competing rules")
    # Research intervention: change the span of the read, keeping output and producer fixed.
    other = dict(edit,emit=edit["emit"].replace("prior","peak"))
    alt = content(workshop.combine(book[row["parent"]-1],edit["target"],projection.render(other)),order)
    probes = [list(x) for n in range(1,6) for x in product((0,1),repeat=n)]
    a,b = (samples(order,t,probes) for t in (row["text"],alt))
    total = different = 0
    witness = None
    for xs,left,right in zip(probes,a,b,strict=True):
        total += 1
        require(left["rain_totals"]==right["rain_totals"],"changed supplier")
        if left["record_hours"]!=right["record_hours"]:
            different += 1
            witness = witness or dict(input=xs,history=left["rain_totals"],
                        prior=left["record_hours"],peak=right["record_hours"])
    output[name] = dict(probes=total,differences=different,witness=witness,
                        source=version(row["text"]),alternative=alt)
    return output


def assess(path,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    rows = decode(read(path))
    require(rows==check(),"span drift")
    order,_ = material(205,"q3","b",None)
    bank = snapshot(private/"e205/exam",decode(read(Path("records/e205/results.json")))["criteria"])
    tests = decode(bank["q3.exam.json"])
    key = "e205-q3-b"
    hit = outcomes(order,rows[key]["alternative"],tests)
    return {key:dict(peak=len(hit) if hit is not None else None,total=sum(map(len,tests.values())))}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(*map(Path,sys.argv[1:])) if sys.argv[1:] else check()))
