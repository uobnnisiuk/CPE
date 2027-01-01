"""After closure only. No hidden data enter the commission or intervention."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import instruments
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e263")


def run(folder,fixed=None):
    raw = read(Path("examples/e263/q1.json"))
    rows = {}
    for b in "ab":
        o,m,calls = receipts(ROOT,"basealone"+b,"q1")
        refused = next(d for d in m["attempts"] if d["screen"]["errors"]==["ValueError forbidden Delete"])
        i = refused["calls"]
        actual = calls[i]
        d = m["attempts"][i]
        require(o==decode(raw) and d["calls"]==i+1 and actual["maximum"]==1600
                and actual["message"]==calls[0]["message"]
                and instruments.incident(o,d["text"])==d["screen"],"changed control")
        for hint in (False,True):
            label = b+("-roles" if hint else "-contract")
            msg = dict(actual["message"])
            msg["text"] = ("The last implementation was refused: ValueError forbidden Delete. "
                "The del statement is outside this execution contract.\n"+
                ("Derive from the request what an input position represents and what an input "
                 "value represents. Distinguish missing state from a legitimate value.\n" if hint else "")+msg["text"])
            old = fixed[label] if fixed is not None else None
            t = cpu()
            item = trial(raw,label,(msg,actual["seed"]),old and old["trial"],arm="baseunit",
                         maximum=1600,record_unusable=True)
            ticks = old["cpu_ns"] if old else cpu()-t
            rows[label] = dict(slot=i+1,refused=version(refused["text"]),message=version(msg),
                               baseline=version(d["text"]),trial=item,cpu_ns=ticks)
            if not old:
                save_new(folder/label,encode(rows[label]))
                print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"changed branch")
    return rows


def score(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    tests = decode(bank["q1.exam.json"])
    o = decode(read(Path("examples/e263/q1.json")))
    scores = {}
    for label,r in rows.items():
        hits = outcomes(o,r["trial"]["product"],tests)
        scores[label] = None if hits is None else [len(hits & set(range(1,25))),len(hits-set(range(1,25)))]
    return scores


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"after.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
