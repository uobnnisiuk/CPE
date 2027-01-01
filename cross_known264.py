"""Known comparisons only. The exercise never grades the rejected material."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import binding,pool,salvage
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_expose264 import screen


def run(folder,fixed=None):
    rows = {}
    for era,key in (("e238","q2"),("e263","q1")):
        raw = read(Path("examples",era,key+".json"))
        for b in "ab":
            label = era+b
            o,m,calls = receipts(Path("records",era),"basealone"+b,key)
            source = next(d for d in m["attempts"] if binding.expose(o,d))
            edit,text = binding.expose(o,source)
            d = screen(o,content(text,o))
            i = source["calls"]
            control = m["attempts"][i]
            row = rows[label] = dict(key=key,source=version(source["text"]),slot=i,
                edit=edit,exposed=d,control=version(control["text"]),next_screen=control["screen"])
            require(salvage.observed(d) and o==decode(raw) and control["calls"]==i+1,"control")
            if d["screen"]["verdict"]=="Pass" or not d["trace"]["passed"]:
                continue
            actual = calls[i]
            require(actual["message"]==calls[0]["message"] and actual["maximum"]==1600,"commission")
            msg = dict(actual["message"])
            msg["text"] = binding.notice(edit["kind"])+msg["text"]
            old = fixed[label] if fixed is not None else None
            t = cpu()
            answer = trial(raw,label,(msg,actual["seed"]),old and old["trial"],arm="baseunit",
                         maximum=1600,record_unusable=True)
            row.update(trial=answer,message=version(msg),cpu_ns=old["cpu_ns"] if old else cpu()-t)
            if not old:
                save_new(folder/label,encode(row))
            if answer["public"].get("layout"):
                new = screen(o,answer["product"])
                if (salvage.observed(new) and pool.complete(d)|pool.complete(new)==
                        {a["name"] for a in o["api"]}):
                    joint = next(salvage.joins(o,new,d),None)
                    if joint:
                        row.update(connection=joint[0],combined=screen(o,content(joint[1],o)))
    require(fixed is None or encode(fixed)==encode(rows),"changed comparison")
    return rows


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    report = {}
    for label,r in rows.items():
        era,key = label[:-1],r["key"]
        pins = decode(read(Path("records",era,"results.json")))["criteria"]
        tests = decode(snapshot(private/era/"exam",pins)[key+".exam.json"])
        o = decode(read(Path("examples",era,key+".json")))
        versions = {k:r[k]["text"] for k in ("exposed","combined") if k in r}
        if r.get("trial",{}).get("public",{}).get("layout"):
            versions["remade"] = r["trial"]["product"]
        report[label] = {}
        for k,text in versions.items():
            hits = outcomes(o,text,tests)
            report[label][k] = None if hits is None else [len(hits & set(range(1,25))),
                                                         len(hits-set(range(1,25)))]
    return report


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"known.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
