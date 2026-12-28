"""Last sealed diagnostic. No assessment results are provided to any call."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,save_new
from cpe.studio import branching,construct
from cpe.studio.work import content
from cpe.studio.workshop import combine
from cross_e108 import trial
from cross_sibling174 import ROOT, assess
from study_outcome import receipts


def extend(path,saved=None):
    out = {}
    for key,pair in decode(read(ROOT/"sibling.json")).items():
        order,material,_ = receipts(ROOT,"tracepair",key)
        active = material["attempts"][material["attempts"][-1]["selected"]-1]
        name,_,others = construct.frontier(order,active)
        head = "def "+name+"(xs):\n"
        def assemble(reply):
            body = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
            return content(combine(active,name,content(body,order)),order)
        out[key] = {}
        for arm in ("retry","independent","available"):
            if arm=="retry":
                msg, = [e["details"]["message"] for e in pair["independent"]["session"]["events"]
                        if e["event"]=="Inference"]
            else:
                prior = pair[arm]["session"]
                view = branching.trace(order,prior["public"])
                base = dict(text=prior["product"],trace=view,units=branching.files(prior["product"],view["calls"]))
                require(construct.frontier(order,base)[0]==name,"changed scope")
                msg = branching.instructions(order,base,dict(route="local",target=name))
                msg["start"] = head
                msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
                msg["text"] = msg["text"].replace("<|","< |")
            p = path.parent/(key+"-77-"+arm)
            stored = saved[key][arm]["session"] if saved else decode(read(p)) if p.exists() else None
            row = trial(encode(order),key,(msg,77),stored,maximum=1600,assemble=assemble,
                        record_unusable=True)
            if stored is None:
                save_new(p,encode(row))
            trace = branching.trace(order,row["public"])
            units = branching.files(row["product"],trace["calls"])
            out[key][arm] = dict(session=row,public=trace["passed"],issue=trace["issue"],
                                 siblings=all(units.get(k)==active["units"][k] for k in others))
    return out


if __name__=="__main__":
    cmd,raw,*more = sys.argv[1:]
    path = Path(raw)
    if cmd=="assess":
        sys.stdout.buffer.write(encode(assess(path,Path(more[0]))))
    elif cmd=="generate":
        save_new(path,encode(extend(path)))
    else:
        rows = decode(read(path))
        require(cmd=="check" and rows==extend(path,rows),"changed continuation")
        sys.stdout.buffer.write(encode(rows))
