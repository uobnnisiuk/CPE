"""Sealed diagnosis only. Change the anchor of one local job, never the retained product."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import branching, construct, salvage
from cpe.studio.work import content
from cpe.studio.workshop import combine
from cross_e108 import trial
from study_location263 import fingerprint
from study_route270 import ERAS, receipts


def anchors():
    for n in (*ERAS,271):
        root = Path(f"records/e{n}")
        for style in (("retune","viable") if n==271 else ("retune",)):
            for b in "ab":
                m = "base"+style+b
                for k in ("q1","q2"):
                    order,book,calls = receipts(root,m,k)
                    a = book["attempts"]
                    if (len(a)<2 or a[0]["plan"]["route"]!="assemble"
                            or a[1]["plan"]["route"]!="reclaim" or a[1]["selected"]!=1
                            or not salvage.observed(a[1]) or a[1]["calls"]>=len(calls)):
                        continue
                    task = construct.frontier(order,a[1])
                    if task and task[2]:
                        yield n,k,m,order,calls,a[1],task


def diagnose(path,old=None,*,opportunities=anchors,expected=3):
    rows = {}
    for n,k,m,o,calls,d,(name,_,other) in opportunities():
        label = f"{n}-{k}-{m}"
        slot = d["calls"]
        c = calls[slot]
        msg = branching.instructions(o,plan=dict(route="local",target=name))
        msg["start"] = "def "+name+"(xs):\n"
        msg["text"] = (branching.stable_request(o,m[4:-1],msg["text"])
                       +"\nOnly the function body remains to be completed. No other definitions.")
        whole = branching.instructions(o)
        whole["text"] = branching.stable_request(o,m[4:-1],whole["text"])
        require(c["maximum"]==1600 and c["node"]=="retry"
                and c["message"]==whole, "expected whole retry")
        raw = read(Path(f"examples/e{n}/{k}.json"))
        require(o==decode(raw),"order changed")

        def replace(reply):
            header = msg["start"]
            src = reply if reply.lstrip().startswith(header.rstrip()) else header+reply
            return content(combine(d,name,content(src,o)),o)

        start = cpu()
        row = trial(raw,label,(msg,c["seed"]),old[label]["trial"] if old else None,
                    maximum=1600,arm="baseunit",record_unusable=True,assemble=replace)
        response, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
        require(all(response[f]==c[f] for f in ("device","maximum","seed")) and
                response["message"]==msg,"different condition")
        view = branching.trace(o,row["public"])
        parts = branching.files(row["product"],view["calls"])
        kept = [k for k in other if parts.get(k)==d["units"][k]]
        data = dict(prefix=[fingerprint(x) for x in calls[:slot]],source=d["candidate"],
                    displaced=fingerprint(c),name=name,available=other,unchanged=kept,
                    original=d["trace"]["passed"],public=view["passed"],trial=row,
                    cpu_ns=old[label]["cpu_ns"] if old else cpu()-start)
        if not old:
            save_new(path/label,encode(data))
            print(label,flush=True)
        rows[label] = data
    require(len(rows)==expected and (old is None or encode(rows)==encode(old)),"scope changed")
    return rows


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for label,data in rows.items():
        n,k,m = label.split("-")
        root = Path("records/e"+n)
        order,_,_ = receipts(root,m,k)
        exam = snapshot(private/root.name/"exam",decode(read(root/"results.json"))["criteria"])
        cases = decode(exam[k+".exam.json"])
        t = data["trial"]
        scores[label] = (len(outcomes(order,t["product"],cases))
                         if t["public"].get("layout") else None)
    return scores


if __name__=="__main__":
    action,f,*args = sys.argv[1:]
    path = Path(f)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/"reuse.json",encode(diagnose(path)))
    else:
        require(action in ("check","score"),"action")
        rows = diagnose(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
