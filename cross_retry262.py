"""Known in-process opportunities. Branch at the actual slot, never borrow later responses."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, components, interventions, instruments, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_opportunity262 import review


def run(folder,fixed=None):
    rows = {}
    for label,row in review().items():
        t = row["timeline"]
        if any(a["slot"]==2 and a["probe"] for a in t):
            continue
        at = next((a for a in t if a["remake"]),None)
        if not at:
            continue
        n,key,b = label[:4],label[4:6],label[6]
        raw = read(Path("examples")/n/(key+".json"))
        o,m,calls = receipts(Path("records")/n,"basereclaim"+b,key)
        i = at["slot"]
        name = at["target"]
        d = m["attempts"][at["active"]-1]
        require(i==4 and decode(raw)==o and d["calls"]==3,"unexpected slot")
        msg = components.commission(o,name,"front")
        def assemble(draft,body):
            live = dict(draft,units=branching.files(draft["text"],draft["trace"]["calls"]))
            return content(workshop.combine(live,name,content(body,o)),o)
        probes = []
        earlier = next((a for a in t if a["probe"] and a["slot"]<i),None)
        if earlier:
            p = m["attempts"][earlier["active"]-1]
            for edit,body in interventions.reductions(o,p,name):
                text = assemble(p,body)
                check = instruments.incident(o,text)
                probes.append(dict(source=p["number"],edit=edit,product=text,public=check))
                if check["verdict"]=="Pass":
                    break
        old = fixed[label] if fixed is not None else None
        t0 = cpu()
        item = trial(raw,label,(msg,calls[i-1]["seed"]),old and old["trial"],arm="baseunit",
                     maximum=900,record_unusable=True,assemble=lambda r:assemble(d,msg["start"]+r))
        ticks = old["cpu_ns"] if old else cpu()-t0
        rows[label] = dict(origin=version(d["text"]),opportunity=at,probes=probes,trial=item,cpu_ns=ticks)
        if not old:
            save_new(folder/label,encode(rows[label]))
            print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"changed retry")
    return rows


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for label,v in rows.items():
        n,key,b = label[:4],label[4:6],label[6]
        root = Path("records")/n
        bank = snapshot(private/n/"exam",decode(read(root/"results.json"))["criteria"])
        tests = decode(bank[key+".exam.json"])
        o,m,calls = receipts(root,"basereclaim"+b,key)
        def hits(text):
            h = outcomes(o,text,tests)
            return len(h) if h is not None else None
        scores[label] = dict(actual=[hits(d["text"]) for d in m["attempts"] if d["calls"]<=4],
                             fresh=hits(v["trial"]["product"]),probes=[hits(p["product"]) for p in v["probes"]])
    return scores


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"retry.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
