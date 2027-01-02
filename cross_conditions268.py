"""A separate, bounded diagnostic budget. No access to QA or later work."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import components
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e268")
REPEAT = ("259-q2-b","261-q2-a")


def cases():
    window = decode(read(ROOT/"window.json"))
    for label,row in sorted(window.items(),key=lambda kv:kv[1]["group"]):
        for f in row["opportunities"]:
            if f["supply"] is None:
                continue
            n,key,b = label.split("-")
            order,_,calls = receipts(Path("records")/("e"+n),row["mode"],key)
            actual = calls[f["slot"]-1]
            require([version(c) for c in calls[:f["slot"]-1]]==f["prefix"]
                    and actual["device"]==row["device"] and actual["seed"]==f["seed"]
                    and actual["maximum"]==900 and actual["node"]=="piece","different slot")
            yield label,f,order,calls


def run(folder,fixed=None):
    rows = {}
    for label,f,order,calls in cases():
        # Other cells have an archived ordinary call with identical request and seed.
        if not label.startswith(("259-","261-")) and label!="265-q2-b":
            continue
        item, = [a for a in order["api"] if a["name"]==f["name"]]
        view = dict(order,api=[item])
        for condition in (["plain","front"] if label in REPEAT else ["plain"]):
            key = label+"-"+condition
            path = folder/key
            msg = components.commission(order,f["name"],"" if condition=="plain" else condition)
            require(version(msg)==f[condition] and key not in rows,"commission")
            prior = fixed[key] if fixed is not None else decode(read(path)) if path.exists() else None
            ticks = cpu()
            t = trial(encode(view),key,(msg,f["seed"]),prior and prior["trial"],
                      maximum=900,arm="baseunit",record_unusable=True,
                      assemble=lambda s:content(msg["start"]+s,view))
            result = dict(trial=t,cpu_ns=prior["cpu_ns"] if prior else cpu()-ticks,
                          prefix=version(f["prefix"]),slot=f["slot"],message=version(msg))
            event, = [e["details"] for e in t["events"] if e["event"]=="Inference"]
            require(event["device"]==calls[f["slot"]-1]["device"] and event["message"]==msg
                    and event["seed"]==f["seed"] and event["maximum"]==900,"trial identity")
            if not prior:
                save_new(path,encode(result))
                print(key,flush=True)
            rows[key] = result
    require(len(rows)==9 and (fixed is None or encode(rows)==encode(fixed)),"trial drift")
    return rows


if __name__=="__main__":
    action,name = sys.argv[1:]
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700,exist_ok=True)
        save_new(path/"conditions.json",encode(run(path)))
    else:
        require(action=="check","action")
        sys.stdout.buffer.write(encode(run(path.parent,decode(read(path)))))
