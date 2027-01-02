"""Known comparisons. Reserve the same historical prefix, never a later result."""
from pathlib import Path
import sys
from time import monotonic_ns
from zipfile import ZipFile

from bench_playbook import cohort
from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import interventions, runtime
from study_compare274 import counts
from study_fork274 import campaign, signature
from study_outcome import receipts
from study_sites280 import panel

ROOT = Path("records/e280")


def schedule():
    sites = decode(read(ROOT/"sites.json"))["starts"]
    for tag,root,key,mode,seed in panel():
        reason = sites[tag]["reason"]
        if reason=="observed local mismatch":
            o,book,_ = receipts(root,mode,key)
            if not interventions.occasion(o,book["attempts"][0],sites[tag]["opportunity"]["target"]):
                continue
            styles = ("editduty","sampleduty")
        elif reason in ("possible return to direct","possible return to reclaim"):
            styles = ("returnwork",)
        else:
            continue
        yield tag,root,key,mode,["base"+style+mode[-1] for style in styles]


def reservation(root,key,mode):
    with ZipFile(root/(mode+".zip")) as z:
        path = key+"/runs/job/"
        raw = z.read(key+"/input.json")
        book = decode(z.read(path+"g3.json"))["material"]
        count = 1 if book["attempts"][0]["units"] else 2
        drafts = book["attempts"][:count]
        d = drafts[-1]
        objective = decode(z.read(path+"objective.json"))
        lim = runtime.allocation(mode)
        require(objective["installation"]==runtime.adapter(mode).profile
                and objective["mode"]==mode and objective["limits"]==lim
                and objective["seed"]==runtime.OPERATING[mode][2],"equipment mismatch")
        events = []
        for line in z.read(path+"events.jsonl").splitlines():
            row = decode(line)
            events.append(row)
            if row["event"]=="Tool" and counts(events)["tools"]==d["tools"]:
                break
        spent = counts(events)
        require(d["calls"]==spent["calls"] and d["tools"]==spent["tools"]
                and events[-1]["details"]["result"]==d["screen"],"wrong cut")
        left = dict(calls=lim["calls"]-spent["calls"],tools=lim["tools"]-spent["tools"]-1,
                    output=lim["output"]-spent["output_tokens"],
                    tokens=lim["tokens"]-spent["input_tokens"]-spent["output_tokens"])
        return dict(state=signature(raw,mode,dict(before_use=drafts),events,left),events=events,
                    wall_ns=decode(z.read(key+".json"))["production_ns"],kind="use")


def targets(prepare=False):
    for tag,root,key,base,modes in schedule():
        old = Path("examples")/root.name
        spec = decode(read(old/"manifest.json"))
        for mode in modes:
            src = Path("examples/e280",tag,mode)
            if prepare:
                src.mkdir(parents=True)
                save_new(src/(key+".json"),read(old/(key+".json")))
                save_new(src/"manifest.json",encode(dict(modes=[mode],
                    orders=[x for x in spec["orders"] if x["key"]==key])))
                pin = key+".exam.json"
                save_new(src/"criteria.json",encode({pin:decode(read(old/"criteria.json"))[pin]}))
            _,orders = cohort(src,[mode])
            require(orders=={key:read(old/(key+".json"))},"different order")
            yield tag,mode,src,reservation(root,key,base)


if __name__=="__main__":
    start = monotonic_ns()
    if sys.argv[1]=="prepare":
        for tag,mode,_,point in targets(True):
            print(tag,mode,point["state"]["remaining"]["calls"])
    else:
        area = Path(sys.argv[1])
        for tag,mode,src,point in targets():
            dest = Path(tag,mode)
            save_new(area/(tag+"-"+mode+".json"),encode({k:v for k,v in point.items() if k!="events"}))
            campaign(src,area/"live"/dest,area/"restore"/dest,mode,point,duties="use")
        save_new(area/"comparison.json",encode(dict(elapsed_ns=monotonic_ns()-start,
            points={str(p.relative_to(area)):decode(read(p)) for p in (area/"restore").rglob("*.json")})))
