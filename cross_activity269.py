"""Separate, researcher-directed one-call trials after the production and QA seal."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new
from cpe.studio import branching,folding,reframe
from cpe.studio.work import content
from cross_e108 import trial
from study_location263 import fingerprint
from study_outcome import receipts

ROOT = Path("records/e269")


def run(path,fixed=None):
    rows = {}
    for key in ("q1","q2"):
        raw = read(Path("examples/e269",key+".json"))
        for b in "ab":
            label = key+b
            order,_,calls = receipts(ROOT,"baseretune"+b,key)
            _,_,plain = receipts(ROOT,"baseunitfirst"+b,key)
            prefix = list(map(fingerprint,calls[:2]))
            require(order==decode(raw) and prefix==list(map(fingerprint,plain[:2]))
                    and calls[2]["seed"]==plain[2]["seed"] and calls[2]["node"]=="piece"
                    and calls[2]["message"]!=plain[2]["message"],"changed starting point")
            pair = key=="q1"
            msg = reframe.reconsider(order,dict(observed=[]),"concise") if pair else branching.instructions(order)
            if not pair:
                _,_,whole = receipts(ROOT,"basealone"+b,key)
                require(msg==whole[0]["message"],"different condition")
            def project(reply):
                return content(folding.project(order,msg["start"]+reply),order)
            old = fixed[label] if fixed is not None else None
            t = cpu()
            row = trial(raw,label,(msg,calls[2]["seed"]),old and old["trial"],maximum=1600,
                        arm="baseunit",record_unusable=True,assemble=project if pair else None)
            data = dict(prefix=prefix,trial=row,cpu_ns=old["cpu_ns"] if old else cpu()-t)
            cell, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
            require(cell["device"]==calls[2]["device"] and cell["message"]==msg
                    and cell["seed"]==calls[2]["seed"],"different request")
            if old is None:
                save_new(path/label,encode(data))
                print(label,flush=True)
            rows[label] = data
    require(fixed is None or encode(rows)==encode(fixed),"changed comparison")
    return rows


def score(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    result = {}
    for label,data in rows.items():
        key = label[:-1]
        order = decode(read(Path("examples/e269",key+".json")))
        tests = decode(bank[key+".exam.json"])
        r = data["trial"]
        hits = outcomes(order,r["product"],tests) if r["public"].get("layout") else None
        counts,offset = {},0
        for item in order["api"]:
            name = item["name"]
            end = offset+len(tests[name])
            counts[name] = sum(offset<i<=end for i in hits) if hits is not None else None
            offset = end
        result[label] = counts
    return result


if __name__=="__main__":
    action,name,*args = sys.argv[1:]
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/"activity.json",encode(run(path)))
    else:
        require(action in ("check","score"),"action")
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
