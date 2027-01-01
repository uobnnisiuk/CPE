"""Known, assisted selection. Ordinary G1 and QA remain outside the challenge."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import crosscheck,instruments
from cross_e108 import trial
from cross_freedom260 import opportunity

ROOT = Path("records/e260")


def run(folder,fixed=None):
    rows = {}
    for b in "ab":
        raw,order,d,seed,initial = opportunity(259,b)
        previous = decode(read(ROOT/"ground.json"))["e259"+b]
        require(previous["trial"]["seed"]==seed and previous["trial"]["product"]==d["text"]
                and previous["proposal"]["move"]=="none","wrong assistance scope")
        # The only assistance. Source quotation, cases and observations remain unchanged.
        claim = dict(previous["proposal"],move="characters")
        plan = crosscheck.relation(order,crosscheck.changes(order),claim,crosscheck.anchors(order,d))
        check = instruments.incident(dict(order,api=plan["api"]),d["text"])
        rows["basis"+b] = dict(active=d["number"],seed=seed,source=version(d["text"]),
                                claim=claim,plan=plan,screen=check)
        if not check.get("failures"):
            continue
        require(check["checked"]==2*len(plan["pairs"]),"incomplete observation")
        for label,msg in [("show",crosscheck.repair_request(order,plan,claim,check)),
                          ("omit",crosscheck.repair_request(order,plan,claim,check,show=False)),
                          ("alone",initial)]:
            key = label+b
            old = fixed[key] if fixed is not None else None
            ticks = cpu()
            item = trial(raw,key,(msg,seed+1),old and old["trial"],arm="baseunit",
                         maximum=1600,record_unusable=True)
            screen = instruments.incident(dict(order,api=plan["api"]),item["product"])
            row = dict(message=version(msg),cpu_ns=old["cpu_ns"] if old else cpu()-ticks,trial=item,
                       screen=screen)
            rows[key] = row
            if not old:
                save_new(folder/key,encode(row))
                print(key,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"different transcript")
    return rows


def scores(rows,exam):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    bank = snapshot(exam,decode(read(Path("records/e259/results.json")))["criteria"])
    cases = decode(bank["q2.exam.json"])
    results = {}
    for k,r in rows.items():
        _,order,d,_,_ = opportunity(259,k[-1])
        hits = outcomes(order,r["trial"]["product"] if "trial" in r else d["text"],cases)
        results[k] = None if hits is None else len(hits)
    return results


if __name__=="__main__":
    action,name,*args = sys.argv[1:]
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/"repair.json",encode(run(path)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if action=="check" else scores(rows,Path(args[0]))))
