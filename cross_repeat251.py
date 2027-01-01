"""A later call with identical commissioning. Never use it to revise a sealed order."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import Halt,decode,encode,read,require,save_new,version
from cpe.studio import components,instruments,runtime
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e251")


def observed(view,body):
    screen = instruments.incident(view,body)
    return screen.get("layout") and screen["checked"]==len(view["api"][0]["tests"])


def measured(order,api,calls,replacement):
    def normalized(i):
        c = calls[i]
        require(c["node"]=="piece" and c["message"]==components.commission(order,api[i]["name"],""),
                "initial scope")
        try:
            return content(c["message"]["start"]+c["response"]["text"],order)
        except Halt as exc:
            require(str(exc)=="unusable draft","unexpected fault")
            return ""
    first = [normalized(i) for i in range(2)]
    if replacement:
        index,body = replacement
        first[index] = body
    if all(observed(dict(order,api=[a]),x) for a,x in zip(api,first,strict=True)):
        text = content("\n".join(first),order)
        return dict(text=text,screen=instruments.incident(order,text))


def run(path,saved=None):
    info = decode(read(ROOT/"duties.json"))
    cases = {}
    for b in "ab":
        mode = "baseunitfirst"+b
        for key,report in info[mode].items():
            label = key+"-"+b
            cases[label] = None
            first = next((r for r in report["roles"] if r["slot"]<=2 and r["complete"]),None)
            if not first:
                continue
            order,book,calls = receipts(ROOT,mode,key)
            api = order["api"]
            index = first["slot"]-1
            entry = api[index]
            original = calls[index]
            msg = original["message"]
            require(entry["name"]==first["target"] and msg==components.commission(order,entry["name"],"")
                    and first["seed"]==runtime.OPERATING[mode][2]+index and
                    calls[0]["node"]==calls[1]["node"]=="piece","unmatched")
            initial = content(msg["start"]+original["response"]["text"],order)
            view = dict(order,api=[entry])
            require(instruments.incident(view,initial)["verdict"]=="Pass","missing baseline")
            seed = runtime.OPERATING[mode][2]+2
            target = path/label
            old = saved[label] if saved is not None else decode(read(target)) if target.exists() else None
            if saved is not None or target.exists():
                require(old and old["trial"]["events"],"missing trial")
            start = cpu()
            item = trial(encode(view),label,(msg,seed),old and old["trial"],maximum=900,
                         assemble=lambda s:content(msg["start"]+s,order),arm="baseunit",
                         record_unusable=True)
            value = dict(target=entry["name"],order=version(order),source=version(original),
                         initial=initial,trial=item,cpu_ns=old["cpu_ns"] if old else cpu()-start,
                         before=measured(order,api,calls,None),
                         after=measured(order,api,calls,(index,item["product"])))
            cases[label] = value
            if not old:
                save_new(target,encode(value))
                print(label,flush=True)
    require(saved is None or encode(saved)==encode(cases),"changed acquisition")
    return cases


def assess(data,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    cases = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    rows = {}
    for label,row in data.items():
        if not row:
            continue
        key,b = label.split("-")
        order,_,_ = receipts(ROOT,"baseunitfirst"+b,key)
        view = dict(order,api=[a for a in order["api"] if a["name"]==row["target"]])
        def score(contract,text):
            passed = outcomes(contract,text,decode(cases[key+".exam.json"])) if text else None
            return len(passed) if passed is not None else None
        rows[label] = dict(first=score(view,row["initial"]),later=score(view,row["trial"]["product"]),
                           before=score(order,row["before"] and row["before"]["text"]),
                           after=score(order,row["after"] and row["after"]["text"]))
    return rows


if __name__=="__main__":
    action,filename,*extra = sys.argv[1:]
    path = Path(filename)
    if action=="run":
        path.mkdir(mode=0o700,exist_ok=True)
        require(not (path/"repeat.json").exists(),"already sealed")
        save_new(path/"repeat.json",encode(run(path)))
    else:
        require(action in ("check","assess"),"action")
        data = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(data if action=="check" else assess(data,Path(extra[0]))))
