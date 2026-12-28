"""Post-seal paired 4B transfer. Identify the first opportunity for a visible offer."""
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require
from cpe.studio.design import ADOPT
from cpe.studio.workshop import action_request
from study_capacity176 import compare, measure
from study_capacity179 import SEEDS, summarize
from study_formula179 import trace
from study_outcome import receipts

STYLES = ("free","visible","plain","phase")
MODES = ["base"+s+"a" for s in STYLES]+["base"+s+"b" for s in reversed(STYLES)]


def fork(old,new):
    def offered(step):
        return (step["node"]=="next" and "adopt" in
                step["message"]["schema"]["properties"]["action"]["enum"])
    def signature(step):
        return {k:v for k,v in step.items() if k!="elapsed_ns"}
    def decision(step):
        msg = step["message"]
        response = step.get("response",{}).get("text","")
        parsed = action_request(lambda *args:response,msg["text"],
                                msg["schema"]["properties"],step["maximum"])
        return parsed and parsed["action"]

    for i,(a,b) in enumerate(zip(old,new),1):
        if signature(a)==signature(b):
            continue
        am, bm = a["message"],b["message"]
        if (offered(a) and offered(b) and a["seed"]==b["seed"] and a["maximum"]==b["maximum"]
                and bm==dict(am,text=am["text"]+ADOPT) and ADOPT not in am["text"]):
            delta = (b["response"]["input"]-a["response"]["input"]
                     if all("response" in step for step in (a,b)) else None)
            return dict(same_prefix=True,call=i,added_tokens=delta,
                        original=decision(a),visible=decision(b))
        return dict(same_prefix=False,call=i)
    return dict(same_prefix=len(old)==len(new),call=None)


def report(root):
    campaign = decode(read(root/"campaign.json"))
    grades = decode(read(root/"results.json"))
    require(campaign["modes"]==MODES and grades["arms"].keys()==set(MODES)==grades["archives"].keys(),
            "cohort")
    keys = ["h1","h2"]
    sequence = schedule(MODES,keys)
    logs, signatures, inputs, shared = {}, {}, {}, {}
    orders = {key:dict(arms={},pairs={}) for key in keys}
    for mode in MODES:
        path = root/(mode+".zip")
        require(digest(read(path))==grades["archives"][mode]
                and grades["arms"][mode].keys()==set(keys),"coverage")
        with ZipFile(path) as archive:
            for key in keys:
                row,sig,pin,kind,objective = measure(root,archive,campaign["cohort"],mode,key,
                                                     grades["arms"][mode][key])
                require(pin==inputs.setdefault(key,pin) and kind=="design" and
                        row["sequence"]==sequence[mode,key] and objective["seed"]==SEEDS[mode[-1]]
                        and objective["limits"]["calls"]==5,"unmatched job")
                for k in ("installation","limits"):
                    require(shared.setdefault(k,objective[k])==objective[k],"different equipment")
                order,data,calls = receipts(root,mode,key)
                row["trace"] = trace(order,data,calls,mode[4:-1])
                logs[key,mode],signatures[key,mode] = calls,sig
                orders[key]["arms"][mode] = row
    combined = {}
    for style in STYLES:
        combined[style] = summarize([o["arms"]["base"+style+s] for o in orders.values() for s in SEEDS])
    overall = summarize([row for o in orders.values() for row in o["arms"].values()])
    for key,order in orders.items():
        for s,seed in SEEDS.items():
            first = compare([signatures[key,"base"+style+s] for style in STYLES])
            paired = fork(logs[key,"basefree"+s],logs[key,"basevisible"+s])
            order["pairs"][str(seed)] = dict(first=first,choice=paired)
    return dict(orders=orders,combined=combined,overall=overall,**shared)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
