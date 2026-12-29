"""E214. Bind blind predictions before use, separately replay choice-label controls."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import instruments, links
from cross_capacity211 import trial
from cross_witness213 import contrast


def inputs():
    order,job,pair,prior,_,obs = contrast()
    yield "press",order,job["target"],pair,prior,obs
    from study_witness211 import discover
    from study_relations205 import material
    order,ds = material(205,"q3","b",None)
    data = discover(order,ds)
    sample = data["observations"]["smallest"]["witness"]
    yield "rain",order,data["target"],data["pair"],ds[data["parent"]-1]["text"],sample


def prompt(order,name,xs):
    target = next(a for a in order["api"] if a["name"]==name)
    case = min((t for t in target["tests"] if t["args"][0]!=xs),
               key=lambda t:abs(len(xs)-len(t["args"][0])))
    spec = dict(order,api=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]])
    spec.update(function=name,first=xs,second=case["args"][0])
    text = ("Derive the required result of the specified function for each input separately "
            "using the request and source data only. Return the exact integer lists in first "
            "and second. Set known false if unsure. JSON only. Order data:\n"+instruments.compact(spec))
    vector = dict(type="array",items=dict(type="integer"))
    schema = links.format_object(dict(first=vector,second=vector,known=dict(type="boolean")))
    return dict(format="json",text=text.replace("<|","< |"),schema=schema),case["expected"]


def pick(reply,observed,expected):
    answer = links.read_reply(reply,["first","second","known"])
    if (not answer or answer["known"] is not True or
            any(type(a) is not list or any(type(x) is not int for x in a)
                for a in (answer["first"],answer["second"]))):
        return dict(raw=None,chosen=None,reason="unknown")
    matched = [i for i,v in enumerate(observed) if v==answer["first"]]
    raw = matched[0] if len(matched)==1 else None
    ok = answer["second"]==expected
    return dict(first=answer["first"],second=answer["second"],raw=raw,
                chosen=raw if ok else None,reason="check" if not ok else
                "unresolved" if raw is None else "match")


def control(entry,order,pair,first,target,sample,swap):
    names = "BA" if swap else "AB"
    evidence = dict(sample)
    evidence[target] = {k:sample[target]["AB"[i]] for k,i in zip(names,(first,1-first))}
    msg = ("Choose which implementation to use for this order. Both A and B meet "
           "the supplied examples. Decide by the original requirements. If neither "
           "is justified, choose hold. Return JSON key choice only. Order data:\n"+
           instruments.compact(order)+"\n"+names[0]+":\n"+pair[first]+"\n"+names[1]+":\n"+
           pair[1-first]+"\nObserved executions, not expected answers:\n"+instruments.compact(evidence))
    request = dict(format="json",text=msg,schema=links.format_object(
        dict(choice=dict(type="string",enum=["A","B","hold"]))))
    if not swap:
        old, = [e["details"] for e in entry["call"]["events"] if e["event"]=="Inference"]
        require(old["message"]==request,"prior prompt mismatch")
    return request


def collect(root,archive=None):
    result = {}
    old = decode(read(Path("records/e213/witness.json")))["rows"]
    def measure(k,size,msg,seed,limit,select):
        path = root/k
        saved = archive[k] if archive is not None else decode(read(path)) if path.exists() else None
        def assemble(reply):
            decision = select(reply)
            result[k] = dict(decision=decision)
            return prior if decision["chosen"] is None else pair[decision["chosen"]]
        start = cpu()
        row = trial(encode(order),k,(msg,seed),saved and saved["call"],maximum=limit,
                    assemble=assemble,arm=size+"unit")
        elapsed = saved["cpu_ns"] if saved else cpu()-start
        require(elapsed>0,"duration")
        result[k].update(call=row,cpu_ns=elapsed)
        if not saved:
            save_new(path,encode(result[k]))
            print(k,row["input"],row["output"],flush=True)
    for label,order,target,pair,prior,sample in inputs():
        req,check = prompt(order,target,sample["xs"])
        observed = [sample[target][letter] for letter in "AB"]
        require(observed[0]!=observed[1] and len(set([prior,*pair]))==3,"no disagreement")
        for size in ("base","large"):
            for seed in (71,83):
                key = f"{label}-{size}-{seed}"
                def choose(reply):
                    a = pick(reply,observed,check)
                    b = pick(reply,observed[::-1],check)
                    require(a["chosen"]==(None if b["chosen"] is None else 1-b["chosen"]),"order")
                    return a
                measure(key,size,req,seed,180,choose)
        if label!="press":
            continue
        for seed in (71,83):
            for first in (0,1):
                index = f"{seed}-{first}-observe"
                entry = old[index]
                control(entry,order,pair,first,target,sample,False)
                msg = control(entry,order,pair,first,target,sample,True)
                def from_label(reply):
                    answer = (links.read_reply(reply,["choice"]) or {}).get("choice")
                    return dict(chosen={"B":first,"A":1-first}.get(answer),answer=answer,
                                original=entry["used"],first=first)
                measure("labels-"+index,"base",msg,seed,80,from_label)
    require(archive is None or archive==result,"prediction drift")
    return result


def score(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for label,order,target,pair,prior,sample in inputs():
        era,key = ("e213","q1") if label=="press" else ("e205","q3")
        exam = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        cases = decode(exam[key+".exam.json"])
        products = {}
        for i,text in enumerate([*pair,prior]):
            hits = outcomes(order,text,cases)
            products[version(text)] = dict(index=i,passed=None if hits is None else len(hits))
        rows[label] = dict(products=products,observed=sample,actual={
            k:products[version(r["call"]["product"])] for k,r in data.items()
            if k.startswith(label) or label=="press" and k.startswith("labels")})
    return rows


if __name__=="__main__":
    mode,file,*args = sys.argv[1:]
    path = Path(file)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(collect(path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = collect(path.parent,decode(read(path)))
        if mode=="assess":
            data = score(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
