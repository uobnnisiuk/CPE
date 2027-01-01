"""Post-seal duty comparison using existing direct components. No release."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import Halt, decode, encode, read, require, save_new, version
from cpe.studio import branching, conditions, instruments, reference
from cpe.studio.work import content
from cross_e108 import trial

ORDERS = Path("examples/e249")


def run(root, old=None):
    jobs = {}
    for key in ("q1","q2"):
        order = instruments.validate(decode(read(ORDERS/(key+".json"))))
        rules = dict(order,api=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]])
        for initial in (71,83):
            for label in (("plain","front") if initial==71 else ("front","plain")):
                tag = f"{key}-{initial}-{label}"
                parts = {}
                for i,a in enumerate(order["api"],1):
                    target = a["name"]
                    msg = reference.question(order,target,direct=True)
                    msg["text"] = branching.stable_request(order,"reclaim",msg["text"])
                    if label=="front":
                        changed = conditions.assignment(msg,rules,target,label)
                        require(changed!=msg,"missing assignment")
                        msg = changed
                    def body(text):
                        return content(msg["start"]+text,order)
                    path = root/(tag+"-"+target)
                    saved = (old[tag]["parts"][target] if old is not None else
                             decode(read(path)) if path.exists() else None)
                    if old is not None or path.exists():
                        require(saved and saved["record"]["events"],"missing receipt")
                    start = cpu()
                    data = trial(encode(dict(order,api=[a])),path.name,(msg,initial+i),
                                 saved and saved["record"],maximum=900,assemble=body,
                                 arm="baseunit",record_unusable=True)
                    item = dict(message=version(msg),purpose=version(a["purpose"]),
                                cpu_ns=saved["cpu_ns"] if saved else cpu()-start,record=data)
                    parts[target] = item
                    if not saved:
                        save_new(path,encode(item))
                        print(path.name,flush=True)
                sources = [parts[a["name"]]["record"]["product"] for a in order["api"]]
                try:
                    product = content("\n".join(sources),order) if all(sources) else ""
                except Halt as exc:
                    if str(exc)!="unusable draft":
                        raise
                    product = ""
                jobs[tag] = dict(g1=version(order),parts=parts,product=product,
                                 public=instruments.incident(order,product))
    require(old is None or encode(jobs)==encode(old),"different diagnostic")
    return jobs


def assess(jobs, private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    pins = decode(read(Path("records/e249/results.json")))["criteria"]
    bank = snapshot(private/"e249"/"exam",pins)
    result = {}
    for tag,job in jobs.items():
        key = tag.split("-")[0]
        order = decode(read(ORDERS/(key+".json")))
        cases = decode(bank[key+".exam.json"])
        def score(api,product):
            passed = outcomes(dict(order,api=api),product,cases)
            return None if passed is None else len(passed)
        result[tag] = dict(parts={a["name"]:score([a],job["parts"][a["name"]]["record"]["product"])
                                  for a in order["api"]},combined=score(order["api"],job["product"]))
    return result


if __name__=="__main__":
    action,filename,*args = sys.argv[1:]
    path = Path(filename)
    if action=="run":
        path.mkdir(exist_ok=True)
        require(not (path/"duties.json").exists(),"responses already sealed")
        save_new(path/"duties.json",encode(run(path)))
    else:
        require(action in ("check","assess"),"unknown action")
        original = decode(read(path))
        data = run(path.parent,original)
        sys.stdout.buffer.write(encode(data if action=="check" else assess(data,Path(args[0]))))
