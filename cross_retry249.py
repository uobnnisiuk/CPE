"""Counterfactual only. Use public observations to decide which job to repeat."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import instruments
from cpe.studio.work import content
from cross_duties249 import ORDERS, trial

BASE = Path("records/e249/duties.json")


def passed(record, api):
    public = record["public"]
    return public["verdict"]=="Pass" and public["checked"]==len(api["tests"]) and not public["errors"]


def compare(root, old=None):
    inputs = decode(read(BASE))
    rows = {}
    for key in ("q1","q2"):
        order = instruments.validate(decode(read(ORDERS/(key+".json"))))
        for seed in (71,83):
            pair = f"{key}-{seed}"
            base = inputs[pair+"-plain"]
            other = inputs[pair+"-front"]
            require(version(order)==base["g1"]==other["g1"],"input drift")
            for label in (["same","retry","change"] if seed==71 else ["same","change","retry"]):
                name = pair+"-"+label
                parts,changes = {},{}
                for api in order["api"]:
                    unit = api["name"]
                    prior = base["parts"][unit]["record"]
                    parts[unit] = prior["product"]
                    if passed(prior,api):
                        continue
                    if label=="same":
                        attempt = other["parts"][unit]["record"]
                        require(attempt["seed"]==prior["seed"],"different start")
                    else:
                        source = (base if label=="retry" else other)["parts"][unit]
                        call, = [e["details"] for e in source["record"]["events"] if e["event"]=="Inference"]
                        msg = call["message"]
                        require(version(msg)==source["message"] and msg["start"]=="def "+unit+"(xs):\n",
                                "different task")
                        path = root/(name+"-"+unit)
                        saved = (old[name]["changes"][unit] if old is not None else
                                 decode(read(path)) if path.exists() else None)
                        if old is not None or path.exists():
                            require(saved and saved["record"]["events"],"incomplete retry")
                        start = cpu()
                        attempt = trial(encode(dict(order,api=[api])),path.name,(msg,seed+3+len(changes)),
                                        saved and saved["record"],maximum=900,record_unusable=True,
                                        assemble=lambda text:content(msg["start"]+text,order),arm="baseunit")
                        item = dict(cpu_ns=saved["cpu_ns"] if saved else cpu()-start,record=attempt)
                        if not saved:
                            save_new(path,encode(item))
                            print(path.name,flush=True)
                    used = passed(attempt,api)
                    if used:
                        parts[unit] = attempt["product"]
                    changes[unit] = dict(({} if label=="same" else item),used=used,
                                         before=version(prior),after=version(attempt))
                text = content("\n".join(parts.values()),order) if all(parts.values()) else ""
                rows[name] = dict(base=version(base),changes=changes,product=text,
                                  public=instruments.incident(order,text))
    require(old is None or encode(old)==encode(rows),"different retries")
    return rows


def assess(rows, root):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    pins = decode(read(Path("records/e249/results.json")))["criteria"]
    bank = snapshot(root/"e249"/"exam",pins)
    result = {}
    for tag,row in rows.items():
        key = tag.split("-")[0]
        order = decode(read(ORDERS/(key+".json")))
        cases = decode(bank[key+".exam.json"])
        ok = outcomes(order,row["product"],cases)
        result[tag] = len(ok) if ok is not None else None
    return result


if __name__=="__main__":
    action,filename,*args = sys.argv[1:]
    path = Path(filename)
    if action=="run":
        path.mkdir(exist_ok=True)
        require(not (path/"retry.json").exists(),"already recorded")
        save_new(path/"retry.json",encode(compare(path)))
    else:
        require(action in ("check","assess"),"invalid action")
        data = compare(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(data if action=="check" else assess(data,Path(args[0]))))
