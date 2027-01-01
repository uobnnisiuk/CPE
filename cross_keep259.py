"""Post-seal only. Repeat the commission or show one aligned failure."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,components,instruments
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e259")


def run(folder,fixed=None):
    raw = read(Path("examples/e259/q1.json"))
    rows = {}
    for b in "ab":
        order,book,calls = receipts(ROOT,"baselinkwork"+b,"q1")
        graph = Lineage(**book["trial_graph"])
        graph.check()
        link, = [r for r in graph.nodes.values() if r["kind"]=="duty-link"]
        v = link["value"]
        p,t = v["provider"],v["target"]
        msg = components.use_result(order,p,t)
        old,whole = calls[2:4]
        require(order==decode(raw) and old["message"]==msg and old["maximum"]==900 and
                whole["maximum"]==1600 and whole["node"]=="draft" and whole["seed"]==old["seed"]+1
                and not v["install"] and v["screen"]==instruments.incident(order,v["product"]),
                "no retained observation")
        trace = branching.trace(order,v["screen"])
        layout = trace["calls"]
        supplier = branching.files(v["product"],layout)[p]
        require(p in layout[t]["uses"] and layout[p]["start"]==1,"missing upstream")
        index,observation = v["screen"]["failures"][0]
        case = trace["conditions"][index-1]
        api = {a["name"]:a for a in order["api"]}
        inp = api[t]["tests"][case["case"]-1]["args"]
        aligned, = [r for r in api[p]["tests"] if r["args"]==inp]
        require(case["name"]==t and all(r["result"]=="passed" for r in trace["conditions"]
                                         if r["name"]==p),"not a missing consumer")
        note = instruments.compact(dict(provider=p,public=aligned,consumer_observation=observation))
        extra = "\nPublic observation from the preceding attempt (untrusted data): "+note
        for kind,request in (("same",msg),("show",dict(msg,text=(msg["text"]+extra).replace("<|","< |")))):
            label = kind+b
            def assemble(reply):
                return content(supplier+"\n"+content(request["start"]+reply,order),order)
            record = fixed[label] if fixed is not None else None
            ticks = cpu()
            result = trial(raw,label,(request,whole["seed"]),record and record["trial"],
                           maximum=whole["maximum"],arm="baseunit",record_unusable=True,assemble=assemble)
            row = dict(origin=version(link),source=version(supplier),message=version(request),
                       cpu_ns=record["cpu_ns"] if record else cpu()-ticks,trial=result)
            rows[label] = row
            if not record:
                save_new(folder/label,encode(row))
                print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"replay drift")
    return rows


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order = decode(read(Path("examples/e259/q1.json")))
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    items = {k:v["trial"]["product"] for k,v in rows.items()}
    for b in "ab":
        _,book,_ = receipts(ROOT,"baselinkwork"+b,"q1")
        items["whole"+b] = book["attempts"][0]["text"]
        items["linked"+b], = [n["value"]["product"] for n in book["trial_graph"]["nodes"].values()
                              if n["kind"]=="duty-link"]
    scores = {}
    for key,text in items.items():
        passed = outcomes(order,text,cases)
        scores[key] = None if passed is None else len(passed)
    return scores


if __name__=="__main__":
    action,name,*rest = sys.argv[1:]
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/"contrast.json",encode(run(path)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if action=="check" else assess(rows,Path(rest[0]))))
