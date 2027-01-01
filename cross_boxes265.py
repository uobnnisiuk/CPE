"""Sealed diagnostic. No dispatch or feedback into the experiment."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,folding,instruments,reframe,salvage
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e265")


def run(folder,fixed=None):
    rows = {}
    raw = read(Path("examples/e265/q2.json"))
    for b in "ab":
        order,book,calls = receipts(ROOT,"basepairwork"+b,"q2")
        d = book["attempts"][0]
        require(order==decode(raw) and d["screen"]["errors"]==["ValueError dependency arity"]
                and calls[1]["node"]=="piece" and calls[1]["maximum"]==900,"context")
        msg = reframe.reconsider(order,dict(observed=[]),"concise")
        def assemble(reply):
            return content(folding.project(order,msg["start"]+reply),order)
        old = fixed[b] if fixed is not None else None
        ticks = cpu()
        row = trial(raw,b,(msg,calls[1]["seed"]),old and old["trial"],maximum=1600,arm="baseunit",
                    record_unusable=True,assemble=assemble)
        data = dict(trial=row,cpu_ns=old["cpu_ns"] if old else cpu()-ticks,
                    base=version(d["text"]),message=version(msg),versions=[])
        inference, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
        require(inference["device"]==calls[1]["device"],"device")
        if not old:
            save_new(folder/b,encode(data))
        if row["public"]["verdict"]!="Pass":
            proposal = dict(text=row["product"],screen=row["public"])
            trace = branching.trace(order,proposal["screen"])
            proposal.update(trace=trace,units=branching.files(proposal["text"],trace["calls"]))
            pair = msg["start"]+inference["response"]["text"]
            for alt in (folding.delivery(order,pair,proposal),salvage.alternative(order,proposal,True)):
                if alt:
                    edit,body = alt
                    text = content(body,order)
                    data["versions"].append(dict(edit=edit,text=text,screen=instruments.incident(order,text)))
        rows[b] = data
    require(fixed is None or encode(rows)==encode(fixed),"changed diagnostic")
    return rows


def score(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order = decode(read(Path("examples/e265/q2.json")))
    tests = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q2.exam.json"])
    counts = {}
    for k,r in rows.items():
        table = [(r["trial"]["product"],r["trial"]["public"])]
        table.extend((v["text"],v["screen"]) for v in r["versions"])
        counts[k] = []
        for text,check in table:
            hits = outcomes(order,text,tests) if check.get("layout") else None
            counts[k].append(len(hits) if hits is not None else None)
    return counts


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"boxes.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
