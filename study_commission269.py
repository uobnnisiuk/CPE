"""Post-seal comparison of two fixed operating paths. No model calls or production decisions."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require
from cpe.studio import components,runtime
from check_duties251 import tracked
from study_duties251 import report
from study_location263 import fingerprint
from study_outcome import receipts
from study_window268 import context

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune","baseunitfirst")


def opportunity(order,front,plain,trace):
    shared = 0
    for first,other in zip(front,plain):
        if fingerprint(first)!=fingerprint(other):
            break
        shared += 1
    row = dict(common=shared,after={name:[c["node"] for c in calls[shared:]]
        for name,calls in (("front",front),("plain",plain))},shadow=None)
    if shared==min(len(front),len(plain)):
        row["difference"] = "length" if len(front)!=len(plain) else "none"
        return row
    a,b = front[shared],plain[shared]
    if any(a[k]!=b[k] for k in ("operation","device","maximum","seed","node")) or a["node"]!="piece":
        row["difference"] = "other"
        return row
    if a["message"]==b["message"]:
        row["difference"] = "same input"
        return row
    if a["state"]!="ok" or b["state"]!="ok":
        row["difference"] = "unavailable"
        return row
    slot = shared+1
    roles = {label:t["roles"] for label,t in trace.items()}
    def prefix(items):
        return [{k:v for k,v in r.items() if k not in ("elapsed_ns","independent")}
                for r in items if r["slot"]<slot]
    require(prefix(roles["front"])==prefix(roles["plain"]),"different prior observations")
    actual = {}
    for label,items in roles.items():
        current, = [r for r in items if r["slot"]==slot]
        actual[label] = current
    target = actual["front"]["target"]
    require(actual["plain"]["target"]==target and a["maximum"]==900 and
            a["message"]==components.commission(order,target,"front") and
            b["message"]==components.commission(order,target,""),"not the same work")
    earlier, = [r for r in roles["front"] if r["target"]==target and r["slot"]<slot]
    satisfied = [r for k,r in context(roles["front"],slot).items() if k!=target and r["complete"]]
    row.update(difference="commission",slot=slot,seed=a["seed"],target=target,earlier=earlier["public"],
               source=None,actual=actual,initial=earlier["slot"])
    if satisfied:
        supplier, = satisfied
        row["source"] = dict(slot=supplier["slot"],target=supplier["target"],body=supplier["body"])
        row["shadow"] = "plain" if earlier["public"] else "front"
        require(all(t["retained"].get(supplier["target"])==supplier["slot"] for t in trace.values()),
                "changed held component")
    return row


def audit(root,exam=None):
    data = decode(read(root/"results.json"))
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,data["criteria"])
    rows = {}
    for b in "ab":
        mode,ordinary = "baseretune"+b,"baseunitfirst"+b
        require(runtime.allocation(mode)==runtime.allocation(ordinary)
                and runtime.adapter(mode).profile==runtime.adapter(ordinary).profile,"different limits")
        rows[mode] = {}
        for key in data["arms"][mode]:
            order,book,first = receipts(root,mode,key)
            other,baseline,second = receipts(root,ordinary,key)
            require(order==other,"order drift")
            tests = decode(bank[key+".exam.json"]) if exam else None
            traced = {label:tracked(root,m,key,tests) for label,m in (("front",mode),("plain",ordinary))}
            row = opportunity(order,first,second,traced)
            row.update(plain=ordinary,same_product=bool(book and baseline and
                book["current"]==baseline["current"]))
            rows[mode][key] = row
    return rows


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("report","audit"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
