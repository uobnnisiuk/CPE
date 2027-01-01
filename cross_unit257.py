"""Post-seal contrast on the final duty. No decisions are returned to production."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,folding,reframe
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_workshop import ordered

ROOT = Path("records/e257")


def opportunity(mode):
    order,book,calls = receipts(ROOT,mode,"q1")
    graph = Lineage(**book["trial_graph"])
    graph.check()
    api = {a["name"]:a for a in order["api"]}
    ready = {}
    for node in ordered(graph):
        v = node["value"]
        if node["kind"]!="duty-result" or v["slot"]>=5 or not v["retained"]:
            continue
        name = v["target"]
        call = calls[v["slot"]-1]
        source = graph.get(v["source"])["value"]["source"]
        require(source==call["message"]["start"]+call["response"]["text"],"source drift")
        if v["passed"]==list(range(1,len(api[name]["tests"])+1)):
            ready[name] = (content(source,dict(order,api=[api[name]])),v["slot"],version(node))
    provider, = ready
    target, = api.keys()-ready.keys()
    last = calls[4]
    require(len(calls)==5 and last["node"]=="piece" and last["maximum"]==900 and
            last["message"]["start"]=="def "+target+"(xs):\n","changed opportunity")
    return provider,target,ready[provider],last["seed"]


def run(folder,fixed=None):
    raw = read(Path("examples/e257/q1.json"))
    order = decode(raw)
    rows = {}
    for b in "ab":
        mode = "basepairwork"+b
        provider,target,(body,slot,origin),seed = opportunity(mode)
        msg = branching.instructions(order,plan=dict(route="local",target=target))
        msg["text"] = branching.stable_request(order,"cohere",msg["text"])
        msg["start"] = "def "+target+"(xs):\n"
        msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
        use = dict(msg,start=msg["start"]+"    shared_value = "+provider+"(xs)\n",
                   text=msg["text"]+"\nThe first assignment already obtains "+provider+
                   "(xs) as shared_value. Use this value directly. Complete "
                   "only the remaining indented body. Do not repeat the header.")
        pair = reframe.reconsider(order,dict(observed=[]),"concise")
        for kind,request in (("local",msg),("use",use),("pair",pair)):
            name = kind+b
            def assemble(reply):
                src = request["start"]+reply
                if kind=="pair":
                    return content(folding.project(order,src),order)
                return content(body+"\n"+content(src,order),order)
            old = fixed[name]["trial"] if fixed is not None else None
            start = cpu()
            item = trial(raw,name,(request,seed),old,maximum=900,arm="baseunit",
                         record_unusable=True,assemble=assemble)
            data = dict(trial=item,cpu_ns=fixed[name]["cpu_ns"] if old else cpu()-start,
                        message=version(request),mode=mode,target=target,supplier=provider,
                        slot=slot,origin=origin,body=version(body))
            rows[name] = data
            if fixed is None:
                save_new(folder/name,encode(data))
                print(name,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"transcript drift")
    return rows


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order = decode(read(Path("examples/e257/q1.json")))
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    scores = {}
    for key,v in rows.items():
        score = outcomes(order,v["trial"]["product"],cases)
        scores[key] = len(score) if score is not None else None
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
