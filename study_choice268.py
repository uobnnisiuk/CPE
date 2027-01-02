"""A paired, one-slot diagnostic. Public selection is separate from independent scoring."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import Halt,decode,digest,encode,read,require,version
from cpe.studio import branching,components,instruments,runtime
from cpe.studio.work import content
from cross_conditions268 import ROOT,cases,REPEAT
from study_outcome import receipts


def decide(passed):
    # Defined before the new ordinary calls. No name, seed, or subsequent observation.
    return "plain" if passed else "front"


def plain_source(root,key,b):
    if root.name=="e267":
        log = decode(read(root/"plain.json"))[b]
        return "plain.json",log["calls"]
    mode = ("baseunitfirst" if root.name=="e251" else "basepairwork")+b
    path = root/(mode+".zip")
    require(digest(read(path))==decode(read(root/"results.json"))["archives"][mode],"archive")
    with ZipFile(path) as z:
        obj = decode(z.read(key+"/runs/job/objective.json"))
        require(obj["installation"]==runtime.adapter(mode).profile,"archive station")
    return mode,receipts(root,mode,key)[2]


def check_call(order,name,call,pos,seed,device):
    msg = components.commission(order,name,pos)
    reply = call["response"]
    require(call["seed"]==reply["seed"]==seed and call["device"]==device.profile["id"]
            and call["state"]=="ok" and call["maximum"]==900 and msg==call["message"]
            and version(device.prompt(msg))==reply["prompt"],"not the same opportunity")
    view = dict(order,api=[a for a in order["api"] if a["name"]==name])
    body,hits = None,None
    try:
        body = content(msg["start"]+reply["text"],view)
    except Halt as exc:
        require(str(exc)=="unusable draft","different refusal")
    if body:
        obs = branching.trace(view,instruments.incident(view,body))
        if set(obs["calls"])=={name} and all(t["result"]!="unobserved" for t in obs["conditions"]):
            hits = obs["passed"]
    info = dict(actual=hits,body=version(body),message=version(msg),seed=seed,
                tokens=[reply["input"],reply["output"]],elapsed_ns=call["elapsed_ns"])
    return info,body


def observe(label,f,order,calls,new,tests=None):
    n,key,b = label.split("-")
    root = Path("records/e"+n)
    device = runtime.adapter("baseretune"+b)
    slot = f["slot"]
    name = f["name"]
    other, = [a for a in order["api"] if a["name"]!=name]
    start = runtime.OPERATING["baseretune"+b][2]
    require(f["supply"]<slot and f["initial"]<slot and
            calls[slot-1]["node"]=="piece" and f["seed"]==start+slot-1,"timeline")
    source = calls[f["supply"]-1]
    supply,part = check_call(order,other["name"],source,"front" if f["supply"]>2 else "",
                             start+f["supply"]-1,device)
    require(len(supply["actual"])==len(other["tests"]),"missing support")
    result = dict(source=f["supply"],held=version(part),target=name,state=f["state"],
                  choice=decide(f["earlier"]),versions={})
    previous = f["earlier"]
    by_label = {"initial":calls[f["initial"]-1],"front":calls[slot-1]}
    if label+"-plain" in new:
        result["origin"] = "trial"
    else:
        origin,log = plain_source(root,key,b)
        result["origin"] = origin
        by_label["plain"] = log[slot-1]
        require(log[slot-1]["node"]=="piece","different activity")
    for condition in ["plain","front"]:
        if label+"-"+condition in new:
            item = new[label+"-"+condition]
            require(item["slot"]==slot and item["prefix"]==version(f["prefix"]),"prefix")
            event, = [e["details"] for e in item["trial"]["events"] if e["event"]=="Inference"]
            by_label["repeat" if condition=="front" else condition] = event
    require(("repeat" in by_label)==(label in REPEAT),"repeat panel")
    for method,call in by_label.items():
        pos = "front" if method in ("front","repeat") else ""
        seed = start+f["initial"]-1 if method=="initial" else f["seed"]
        row,body = check_call(order,name,call,pos,seed,device)
        hits = row["actual"]
        if method=="initial":
            require(hits==previous,"wrong initial")
            original = body
        take = hits is not None and (previous is None or set(hits)>set(previous))
        live = body if take else original
        held = hits if take else previous
        row.update(taken=take,retained=held,public=None,product=None)
        text = None
        if held is not None:
            parts = {name:live,other["name"]:part}
            text = content("\n".join(parts[a["name"]] for a in order["api"]),order)
            report = instruments.incident(order,text)
            obs = branching.trace(order,report)
            row["product"] = version(text)
            if obs["calls"] and all(c["result"]!="unobserved" for c in obs["conditions"]):
                row["public"] = obs["passed"]
        if tests is None:
            result["versions"][method] = row
        else:
            from study_movement153 import outcomes
            ok = outcomes(order,text,tests) if row["public"] is not None else None
            result["versions"][method] = None if ok is None else len(ok)
    if tests is None:
        _,book,_ = receipts(root,"baseretune"+b,key)
        linked = [d for d in book["attempts"] if d["plan"]["route"]=="assemble"]
        require([version(d["text"]) for d in linked]==
                [v for v in [result["versions"]["front"]["product"]] if v],"actual assembly")
    return result


def study(private=None):
    new = decode(read(ROOT/"conditions.json"))
    rows = {}
    for label,f,order,calls in cases():
        tests = None
        if private:
            from studio_evidence import snapshot
            n,key,b = label.split("-")
            era = "e"+n
            original = decode(read(Path("records",era,"results.json")))
            tests = decode(snapshot(private/era/"exam",original["criteria"])[key+".exam.json"])
        require(label not in rows,"multiple repeat opportunities")
        rows[label] = observe(label,f,order,calls,new,tests)
    require(len(rows)==12,"missing comparison")
    if private:
        return {label:v["versions"] for label,v in rows.items()}
    selected = {k:r for k,r in rows.items() if k.startswith(("259-","261-"))}
    successes = {arm:[label for label,r in selected.items() if
                 len(r["versions"][r["choice"] if arm=="choice" else arm]["public"] or [])==
                 sum(len(a["tests"]) for a in decode(read(Path("examples/e"+label[:3],
                        label.split("-")[1]+".json")))["api"])] for arm in ("plain","front","choice")}
    wins = set(successes["choice"])
    adopt = all(wins>set(successes[x]) for x in ("plain","front")) and len(
        {s.rsplit("-",1)[0] for s in wins-set(successes["front"])})>=2
    return dict(rows=rows,selection=successes,advance=adopt)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if sys.argv[1:] else None)))
