"""Compare the interventions after sealing, never another production attempt."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio import branching, contrast, instruments, lab_worker, links
from cpe.studio.lineage import Lineage
from cross_e108 import trial
from study_outcome import receipts


ROOT = Path("records/e174")


def compare(order,base,unit,plan,answer,initial,recorded=None):
    """Intervention effects relative to the same base, even after A is retained."""
    out = {}
    for tag,text in contrast.variants(order,base,answer):
        trace = branching.trace(order,instruments.incident(order,text))
        outcome = lab_worker.run({"product.py":text},unit,plan["input"])
        if recorded is not None:
            if tag not in recorded:
                require(any(v["public"]==list(range(1,len(trace["conditions"])+1))
                            for v in out.values()),"missing arm")
                break
            item,reading = recorded[tag]
            require(item["text"]==text and trace==item["trace"] and outcome==reading,"arm drift")
        ok = initial["ok"] and outcome["ok"]
        before,after = set(base["trace"]["passed"]),set(trace["passed"])
        # Audit typed values as well as the controller's Python comparisons.
        both = ok and initial.get("trace") and outcome.get("trace")
        out[tag] = dict(typedOutputChanged=version(outcome["value"])!=version(initial["value"]) if ok else None,
                        typedSampleChanged=version(outcome["trace"])!=version(initial["trace"]) if both else None,
                        product=digest(text.encode()),observed=outcome,
                        public=sorted(after),gained=sorted(after-before),lost=sorted(before-after),
                        outputChanged=outcome.get("value")!=initial.get("value") if ok else None,
                        sampleChanged=outcome.get("trace")!=initial.get("trace") if ok else None)
    if recorded is not None:
        require(out.keys()==recorded.keys(),"wrong arms")
    return out


def assess(key,path,saved=None):
    order,data,calls = receipts(ROOT,"tracepair",key)
    if not data:
        return dict(status="no material")
    graph = Lineage(**data["trial_graph"])
    graph.check()
    steps = [node for node in graph.nodes.values() if node["kind"]=="interventions"]
    if not steps:
        return dict(status="no intervention")
    step, = steps
    v = step["value"]
    book = data["attempts"]
    base = book[v["base"]-1]
    name,example = contrast.target(order,base)
    details = graph.get(v["hypothesis"])["value"]
    require(name==v["unit"]==details["unit"] and base["candidate"]==details["base"],"source drift")
    def measurement(item,ref):
        row = graph.get(ref)["value"]
        result = lab_worker.run({"product.py":item["text"]},name,plan["input"])
        require(row==dict(files={"product.py":version(item["text"])},entry=name,
                          xs=plan["input"],result=result),"changed measurement")
        return result
    pred, = [e for e in calls if e["node"]=="predict"]
    edit, = [e for e in calls if e["node"]=="intervene"]
    require(pred["message"]==contrast.focused(order,base,name),"selection drift")
    plan = contrast.experiment(pred["response"]["text"],name,base,example)
    require(plan==details["plan"],"changed prediction")
    initial = measurement(base,details["measured"])
    prompt = contrast.local(order,base,name,plan,initial)
    answer = edit["response"]["text"]
    require(prompt==edit["message"] and details["proposal"]==links.read_reply(
        answer,prompt["schema"]["properties"]),"unbound proposal")
    recorded = {}
    for tag,arm in v["arms"].items():
        d = book[arm["number"]-1]
        require(d["plan"]["route"]=="factorial" and
                v["hypothesis"] in graph.get(d["candidate"])["parents"],"unrelated candidate")
        recorded[tag] = d,measurement(d,arm["reading"])
    seen = compare(order,base,name,plan,answer,initial,recorded)
    for tag,effect in seen.items():
        require(all(effect[k]==v["arms"][tag][k] for k in
                    ("outputChanged","sampleChanged","gained","lost")),"misreported effect")
    # Withhold only the sampled locals from an otherwise identical call.
    bare = {k:r for k,r in initial.items() if k!="trace"}
    alternate = contrast.local(order,base,name,plan,bare)
    store = path/key
    past = saved["session"] if saved else decode(read(store)) if store.exists() else None
    session = trial(encode(order),key,(alternate,edit["seed"]),past,maximum=edit["maximum"],
                    assemble=lambda _:base["text"])
    if past is None:
        save_new(store,encode(session))
    turn, = [e["details"] for e in session["events"] if e["event"]=="Inference"]
    require(turn["maximum"]==edit["maximum"] and turn["device"]==edit["device"],"setup mismatch")
    other = turn["response"]["text"]
    following = [d for d in book if d["calls"]>edit["number"]]
    scope = [n["value"] for n in graph.nodes.values()
             if n["kind"]=="scope" and version(step) in n["parents"]]
    received = [e["number"] for e in calls if e["node"]=="retry" and
                "\nMeasured on earlier "+name+" only." in e["message"]["text"]]
    return dict(status="compared",unit=name,plan=plan,source=v["base"],initial=initial,
                packet_calls=received,
                start=base["trace"]["passed"],proposal=details["proposal"],trace=seen,
                retained=v["active"],next_scope=scope,after=[dict(number=d["number"],
                    selected=d["selected"],public=d["trace"]["passed"]) for d in following],
                session=session,withheld=compare(order,base,name,plan,other,initial))


if __name__=="__main__":
    cmd,raw = sys.argv[1:]
    path = Path(raw)
    require(cmd in ("generate","check"),"operation")
    saved = decode(read(path)) if cmd=="check" else None
    keys = sorted(decode(read(ROOT/"results.json"))["arms"]["tracepair"])
    result = {k:assess(k,path.parent,saved[k] if saved is not None else None) for k in keys}
    if saved is None:
        save_new(path,encode(result))
    else:
        require(result==saved,"attribution drift")
        sys.stdout.buffer.write(encode(result))
