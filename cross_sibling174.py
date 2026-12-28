"""One extra, paired production call after sealing, not a new delivery."""
from pathlib import Path
import sys

from cpe.plant import decode,digest,encode,read,require,save_new
from cpe.studio import branching,construct
from cpe.studio.work import content
from cpe.studio.workshop import combine
from cross_e108 import trial
from study_movement153 import outcomes
from study_outcome import receipts

ROOT = Path("records/e174")


def compare(folder,old=None):
    results = {}
    for key in sorted(decode(read(ROOT/"results.json"))["arms"]["tracepair"]):
        order,data,calls = receipts(ROOT,"tracepair",key)
        if not data:
            continue
        active = data["attempts"][data["attempts"][-1]["selected"]-1]
        task = construct.frontier(order,active)
        if not task or not task[2]:
            continue
        name,_,others = task
        require(calls[-1]["seed"]==75,"unexpected frontier")
        head = "def "+name+"(xs):\n"
        def assemble(reply):
            text = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
            return content(combine(active,name,content(text,order)),order)
        pair = {}
        for tag in ("independent","available"):
            msg = branching.instructions(order,plan=dict(route="local",target=name))
            msg["text"] += ("\nSome other installed functions passed their examples. "
                            "Inspect any available code for useful computations. Check meanings "
                            "and assumptions against the order. The code could be wrong.\n")
            if tag=="available":
                msg["text"] += "\n".join(active["units"][k] for k in others)
            msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
            msg["text"] = msg["text"].replace("<|","< |")
            msg["start"] = head
            p = folder/(key+"-"+tag)
            prior = old[key][tag]["session"] if old else decode(read(p)) if p.exists() else None
            row = trial(encode(order),key,(msg,76),prior,maximum=1600,
                        assemble=assemble,record_unusable=True)
            if prior is None:
                save_new(p,encode(row))
            trace = branching.trace(order,row["public"])
            units = branching.files(row["product"],trace["calls"])
            pair[tag] = dict(session=row,public=trace["passed"],issue=trace["issue"],
                             siblings=all(units.get(k)==active["units"][k] for k in others))
        results[key] = pair
    return results


def assess(path,exam):
    from studio_evidence import criteria,snapshot
    source = Path("examples/e174")
    requests = {r["key"]:read(source/(r["key"]+".json"))
                for r in decode(read(source/"manifest.json"))["orders"]}
    bank = snapshot(exam,criteria(source,requests))
    result = {}
    for key,pair in decode(read(path)).items():
        result[key] = {}
        for tag,item in pair.items():
            body = item["session"]["product"]
            checks = outcomes(decode(requests[key]),body,decode(bank[key+".exam.json"]))
            result[key][tag] = dict(product=digest(body.encode()),
                                    passed=len(checks) if checks is not None else None)
    return result


if __name__=="__main__":
    cmd,raw,*more = sys.argv[1:]
    path = Path(raw)
    if cmd=="assess":
        sys.stdout.buffer.write(encode(assess(path,Path(more[0]))))
    elif cmd=="generate":
        save_new(path,encode(compare(path.parent)))
    else:
        data = decode(read(path))
        require(cmd=="check" and data==compare(path.parent,data),"changed repetition")
        sys.stdout.buffer.write(encode(data))
