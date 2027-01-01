"""After closure only. Keep model proposal, scope test and investigator edits distinct."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import contrast,links,instruments,workshop
from cpe.studio.work import content
from cross_e108 import trial
from cross_pair264 import public
from study_outcome import receipts

ROOT = Path("records/e265")


def run(folder,fixed=None):
    raw = read(Path("examples/e265/q2.json"))
    o,m,calls = receipts(ROOT,"baseobservea","q2")
    d = m["attempts"][1]
    name,case = contrast.target(o,d)
    why, = [r["result"] for r in d["trace"]["conditions"] if r["result"]!="passed"]
    require(o==decode(raw) and d["calls"]==4 and calls[4]["seed"]==75 and
            name=="small_boxes" and calls[4]["maximum"]==1600,"slot")
    msg = contrast.local(o,d,name,None,dict(required=case,result=why))
    t = cpu()
    item = trial(raw,"scope",(msg,75),fixed and fixed["trial"],arm="baseunit",
                 maximum=490,record_unusable=True,assemble=lambda reply:d["text"])
    row = dict(trial=item,message=version(msg),cpu_ns=fixed["cpu_ns"] if fixed else cpu()-t)
    if not fixed:
        save_new(folder/"receipt",encode(row))
    reply, = [e["details"]["response"]["text"] for e in item["events"] if e["event"]=="Inference"]
    idea = links.read_reply(reply,msg["schema"]["properties"])
    versions = {k:text for k,text in contrast.variants(o,d,reply)
                if all(int(idea["line"+i]) in contrast.labels(d,name) for i in k)}
    original = d["text"]
    first = d["units"]["large_boxes"]
    require(original.count("return [-1] * len(xs)")==1 and first.count("result.append(best_large)")==1,
            "investigator sites")
    other = first.replace("def large_boxes(xs)","def small_boxes(xs)").replace(
                  "result.append(best_large)","result.append(best_small)")
    versions.update(base=original,scope=original.replace("return [-1] * len(xs)","pass"),
                    reuse=content(workshop.combine(d,name,other),o))
    entry, = [a for a in o["api"] if a["name"]==name]
    tests = [dict(args=[[x]],expected=[y]) for x,y in zip(case["args"][0],case["expected"],strict=True)]
    view = dict(o,api=[dict(entry,tests=tests)])
    row.update(proposal=idea,split=dict(tests=tests,screen=instruments.incident(view,d["units"][name])),
               **public(o,versions))
    require(fixed is None or encode(fixed)==encode(row),"changed experiment")
    return row


def score(row,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    o = decode(read(Path("examples/e265/q2.json")))
    tests = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q2.exam.json"])
    results = {}
    for k,text in row["products"].items():
        hits = outcomes(o,text,tests) if row["screens"][k].get("layout") else None
        results[k] = None if hits is None else len(hits)
    return results


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"scope.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
