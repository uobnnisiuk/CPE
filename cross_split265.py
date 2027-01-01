"""One information contrast after closure. Original public record only."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import contrast,instruments,links
from cross_e108 import trial
from cross_pair264 import public
from cross_scope265 import ROOT,score
from study_outcome import receipts


def run(folder,fixed=None):
    raw = read(Path("examples/e265/q2.json"))
    o,m,_ = receipts(ROOT,"baseobservea","q2")
    d = m["attempts"][1]
    source = decode(read(ROOT/"scope.json"))
    split = source["split"]
    name,case = contrast.target(o,d)
    entry, = [a for a in o["api"] if a["name"]==name]
    single = dict(o,api=[dict(entry,tests=split["tests"])])
    require(split["screen"]["verdict"]=="Pass" and split["screen"]==
            instruments.incident(single,d["units"][name]),"scope")
    why, = [r["result"] for r in d["trace"]["conditions"] if r["result"]!="passed"]
    facts = dict(required=case,result=why)
    require(source["message"]==version(contrast.local(o,d,name,None,facts)),"context")
    facts["same_function_passed_each_separately"] = split["tests"]
    msg = contrast.local(o,d,name,None,facts)
    require("same_function_passed_each_separately" in msg["text"],"not transmitted")
    t = cpu()
    item = trial(raw,"split",(msg,75),fixed and fixed["trial"],arm="baseunit",maximum=490,
                 record_unusable=True,assemble=lambda reply:d["text"])
    row = dict(trial=item,message=version(msg),cpu_ns=fixed["cpu_ns"] if fixed else cpu()-t)
    if not fixed:
        save_new(folder/"receipt",encode(row))
    reply, = [e["details"]["response"]["text"] for e in item["events"] if e["event"]=="Inference"]
    idea = links.read_reply(reply,msg["schema"]["properties"])
    alternatives = {k:text for k,text in contrast.variants(o,d,reply)
                    if all(int(idea["line"+i]) in contrast.labels(d,name) for i in k)}
    row.update(proposal=idea,**public(o,dict(base=d["text"],**alternatives)))
    require(fixed is None or encode(fixed)==encode(row),"changed exercise")
    return row


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"split.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
