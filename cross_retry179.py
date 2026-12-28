"""Extra independent 4B draws after sealing E179, E182–184 and E186–187. No candidate selection or shipping."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio.comparison import Comparison
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e179")
KEYS = ("g1","g2","g3")


def starts():
    station = Comparison("baseunit")
    prefix = "basefresh" if ROOT.name in ("e189","e191") else "basereuse" if ROOT.name in ("e186","e187") else "baseplain"
    for mode in (prefix+"a",prefix+"b"):
        for key in KEYS:
            order,data,calls = receipts(ROOT,mode,key)
            step = calls[0]
            require(step["maximum"]==840 and step["node"]=="draft"
                    and step["device"]==station.profile["id"]
                    and step["response"]["prompt"]==version(station.prompt(step["message"])),
                    "different direct production prefix")
            yield key, order, step, data["first"]


def compare(folder, saved=None):
    rows = {}
    for key,order,step,_ in starts():
        for seed in range(step["seed"]+1,step["seed"]+5):
            name = key+"-"+str(seed)
            path = folder/name
            old = (saved[name] if saved is not None else decode(read(path)) if path.exists() else None)
            if saved is not None or path.exists():
                require(type(old) is dict,"missing sample")
            # The adapter name only fixes the installation. No library operation is run.
            row = trial(encode(order),name,(step["message"],seed),old,arm="baseunit",
                        record_unusable=True,maximum=step["maximum"])
            if old is None:
                save_new(path,encode(row))
                print(name,row["output"],flush=True)
            else:
                require(encode(row)==encode(old),"changed run")
            rows[name] = row
    return rows


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    summary = {}
    for key,order,step,first in starts():
        accepted = decode(tests[key+".exam.json"])
        def valid(text):
            verdict = evaluate(order,text,accepted)["verdict"]
            require(verdict in ("Pass","Fail"),"inconclusive")
            return verdict=="Pass"

        seed = step["seed"]
        additional = [rows[key+"-"+str(i)] for i in range(seed+1,seed+5)]
        products = [first]+[r["product"] for r in additional]
        summary.setdefault(key,{})[str(seed)] = dict(
            passed=[valid(t) for t in products],
            distinct_texts=len(set(products)),
            additional={k:sum(r[k] for r in additional) for k in ("input","output","wall_ns")})
    return summary


if __name__=="__main__":
    cmd,target,*args = sys.argv[1:]
    if args[-1:] == ["--e182"]:
        ROOT = Path("records/e182")
        KEYS = ("j1","j2","j3","j4")
        args.pop()
    elif args[-1:] == ["--e183"]:
        ROOT = Path("records/e183")
        KEYS = ("k1","k2")
        args.pop()
    elif args[-1:] == ["--e184"]:
        ROOT = Path("records/e184")
        KEYS = ("l1","l2")
        args.pop()
    elif args[-1:] == ["--e186"]:
        ROOT = Path("records/e186")
        KEYS = ("m1","m2","m3","m4")
        args.pop()
    elif args[-1:] == ["--e187"]:
        ROOT = Path("records/e187")
        KEYS = ("n1","n2")
        args.pop()
    elif args[-1:] == ["--e189"]:
        ROOT = Path("records/e189")
        KEYS = ("p1","p2","p3")
        args.pop()
    elif args[-1:] == ["--e191"]:
        ROOT = Path("records/e191")
        KEYS = ("r1","r2")
        args.pop()
    path = Path(target)
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        save_new(path/"retry.json",encode(compare(path)))
    else:
        raw = read(path)
        rows = compare(path.parent,decode(raw))
        require(encode(rows)==raw,"changed samples")
        if cmd=="check":
            sys.stdout.buffer.write(raw)
        elif cmd=="assess":
            sys.stdout.buffer.write(encode(assess(rows,Path(args[0]))))
        else:
            raise ValueError(cmd)
