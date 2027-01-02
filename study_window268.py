"""Identify real repeat commissions from their public histories, before looking ahead."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import components,runtime
from check_duties251 import tracked
from study_outcome import receipts

ERAS = (251,259,261,263,265,267)


def context(roles,slot):
    previous = {}
    for r in roles:
        if r["slot"]>=slot:
            break
        if r["kept"]:
            previous[r["target"]] = r
    return previous


def survey():
    rows = {}
    for n in ERAS:
        root = Path(f"records/e{n}")
        logs = decode(read(root/"duties.json"))
        pins = decode(read(root/"results.json"))["archives"]
        for b in "ab":
            mode = "baseretune"+b
            profile = runtime.adapter(mode).profile
            path = root/(mode+".zip")
            require(digest(read(path))==pins[mode],"archive")
            for key,report in logs[mode].items():
                order,_,calls = receipts(root,mode,key)
                with ZipFile(path) as archive:
                    obj = decode(archive.read(key+"/runs/job/objective.json"))
                require(obj["installation"]==profile and obj["limits"]==runtime.allocation(mode)
                        and order==decode(read(Path("examples",root.name,key+".json")))
                        and tracked(root,mode,key)==report,"wrong setup or duty ledger")
                roles = report["roles"]
                row = rows[f"{n}-{key}-{b}"] = dict(group="select" if n in (259,261) else "explore",
                        order=version(order),mode=mode,device=profile["id"],opportunities=[])
                for rec in roles:
                    slot,name = rec["slot"],rec["target"]
                    initial = next(x for x in roles if x["target"]==name)
                    if initial is rec:
                        continue
                    before = context(roles,slot)
                    other = [r for k,r in before.items() if k!=name and r["complete"]]
                    old = calls[initial["slot"]-1]
                    issued = calls[slot-1]
                    msg = components.commission(order,name,"")
                    require(initial["position"]=="plain" and rec["position"]=="front" and
                            old["message"]==msg and issued["message"]["text"].endswith(msg["text"])
                            and issued["message"]["start"]==msg["start"] and
                            old["maximum"]==issued["maximum"]==900 and old["seed"]!=issued["seed"],
                            "changed commission")
                    hits = initial["public"]
                    row["opportunities"].append(dict(slot=slot,name=name,seed=issued["seed"],
                        initial=initial["slot"],earlier=hits,limit=initial["output"]==900,
                        state="unobserved" if hits is None else "partial" if hits else "zero",
                        supply=other[0]["slot"] if other else None,
                        prefix=[version(c) for c in calls[:slot-1]],
                        plain=version(msg),front=version(issued["message"])))
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(survey()))
