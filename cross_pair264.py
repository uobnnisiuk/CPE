"""Same immutable base for each intervention. Never import a grade into production."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import contrast,instruments,links,branching
from cross_e108 import trial
from study_outcome import receipts
from study_window235 import study as window


def panel():
    _,order,variants = window()
    yield 234,"q2",order,dict(zip(("base","A","B","AB"),(variants[k] for k in
        ("neither","source","recipient","both"))))
    o,m,_ = receipts(Path("records/e263"),"basealonea","q1")
    data = decode(read(Path("records/e263/boundary.json")))
    yield 263,"q1",o,dict(base=m["current"],**{k:data[t]["trial"]["product"]
                                for k,t in zip(("A","B","AB"),("report","origin","both"))})


def results(sets):
    item = dict(counts={k:len(v) if v is not None else None for k,v in sets.items()})
    if set(sets)=={"base","A","B","AB"} and all(v is not None for v in sets.values()):
        start,a,b,both = [sets[k] for k in ("base","A","B","AB")]
        prior = start|a|b
        item.update(novel=len(both-prior),lost=len(prior-both),lost_base=len(start-both),
                    net_interaction=len(both)-len(a)-len(b)+len(start),
                    restored=len(((start-a)|(start-b)) & both))
    return item


def public(order,series):
    views = {k:instruments.incident(order,t) for k,t in series.items()}
    traces = {k:branching.trace(order,s) for k,s in views.items()}
    hits = {k:(set(t["passed"]) if all(r["result"]!="unobserved" for r in t["conditions"])
               else None) for k,t in traces.items()}
    return dict(products=series,screens=views,measurement=results(hits))


def run(folder,fixed=None):
    rows = {}
    for n,key,o,series in panel():
        rows[str(n)] = public(o,series)
        raw = read(Path(f"examples/e{n}/{key}.json"))
        start = series["base"]
        trace = branching.trace(o,rows[str(n)]["screens"]["base"])
        d = dict(text=start,trace=trace,units=branching.files(start,trace["calls"]))
        name,case = contrast.target(o,d)
        error = next(r["result"] for r in trace["conditions"] if
                     r["name"]==name and r["result"] not in ("passed","unobserved"))
        msg = contrast.local(o,d,name,None,dict(required=case,result=error))
        require(o==decode(raw) and len(msg["text"].encode())<=6100,"order or size")
        for seed in (71,83):
            label = f"{n}-{seed}"
            old = fixed[label] if fixed is not None else None
            t = cpu()
            item = trial(raw,label,(msg,seed),old and old["trial"],arm="baseunit",
                         maximum=490,record_unusable=True,assemble=lambda reply:start)
            ticks = old["cpu_ns"] if old else cpu()-t
            reply, = [e["details"]["response"]["text"] for e in item["events"] if e["event"]=="Inference"]
            idea = links.read_reply(reply,msg["schema"]["properties"])
            edits = {k:text for k,text in contrast.variants(o,d,reply)
                     if all(int(idea["line"+i]) in contrast.labels(d,name) for i in k)}
            rows[label] = dict(target=name,message=version(msg),trial=item,proposal=idea,
                               cpu_ns=ticks,**public(o,dict(base=start,**edits)))
            if not old:
                save_new(folder/label,encode(rows[label]))
                print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"changed pair")
    return rows


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    report = {}
    for n,key,o,_ in panel():
        pins = decode(read(Path(f"records/e{n}/results.json")))["criteria"]
        tests = decode(snapshot(private/f"e{n}/exam",pins)[key+".exam.json"])
        for label,r in rows.items():
            if label.split("-")[0]==str(n):
                report[label] = results({k:outcomes(o,text,tests) for k,text in r["products"].items()})
    return report


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"pair.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
