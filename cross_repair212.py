"""Post-seal diagnostic of which broken API is attempted first and what it sees."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import branching, workshop
from cpe.studio.work import content
from cross_capacity211 import trial
from study_outcome import receipts

ROOT = Path("records/e212")


def request(order,name):
    msg = branching.instructions(order,plan=dict(route="local",target=name))
    msg["start"] = "def "+name+"(xs):\n"
    msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
    msg["text"] = msg["text"].replace("<|","< |")
    return msg


def prepare(size,style):
    order,book,calls = receipts(ROOT,size+"unita","q1")
    prior,second = book["attempts"][:2]
    original = calls[1]
    target = second["plan"]["target"]
    require(original["seed"]==72 and original["maximum"]==1600 and
            request(order,target)==original["message"],"baseline mismatch")
    trace = prior["trace"]
    names = [api["name"] for api in order["api"]]
    require(len(names)==2 and all(not trace["calls"][n]["uses"] for n in names)
            and target==min(names) and target!=names[0],"independent API pair")
    failed = {}
    for row in trace["conditions"]:
        if row["result"]!="passed":
            failed.setdefault(row["name"],row["result"])
    require(failed.keys()==set(names),"different repair opportunity")
    name = names[0]
    msg = request(order,name)
    if style in ("source","observed"):
        msg["text"] += "\nCurrent definition (data):\n"+prior["units"][name]
    if style=="observed":
        msg["text"] += "\nFirst observed public mismatch (data):\n"+failed[name]
    msg["text"] = msg["text"].replace("<|","< |")
    def assemble(reply):
        head = msg["start"]
        source = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
        return content(workshop.combine(prior,name,content(source,order)),order)
    return order,msg,assemble


def collect(root,archive=None):
    rows = {}
    for size in ("large","base"):
        for style in ("scope","source","observed"):
            name = size+"-"+style
            order,msg,assemble = prepare(size,style)
            path = root/name
            stored = archive[name] if archive is not None else decode(read(path)) if path.exists() else None
            start = cpu()
            row = trial(encode(order),name,(msg,72),stored and stored["call"],record_unusable=True,
                        maximum=1600,assemble=assemble,arm=size+"unit")
            elapsed = stored["cpu_ns"] if stored else cpu()-start
            require(elapsed>0,"CPU")
            rows[name] = dict(cpu_ns=elapsed,call=row)
            if not stored:
                save_new(path,encode(rows[name]))
                print(name,row["input"],row["output"],flush=True)
    require(archive is None or rows==archive,"diagnostic drift")
    return rows


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(private/"e212/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    products = {k:r["call"]["product"] for k,r in data.items()}
    for size in ("large","base"):
        order,book,_ = receipts(ROOT,size+"unita","q1")
        for label,d in zip(("initial","normal"),book["attempts"][:2],strict=True):
            products[size+"-"+label] = d["text"]
    scores = {}
    for label,text in products.items():
        counts,offset = {},0
        ids = outcomes(order,text,cases)
        for api in order["api"]:
            name = api["name"]
            end = offset+len(cases[name])
            counts[name] = sum(offset<i<=end for i in ids) if ids is not None else None
            offset = end
        scores[label] = counts
    return scores


if __name__=="__main__":
    mode,file,*args = sys.argv[1:]
    path = Path(file)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(collect(path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = collect(path.parent,decode(read(path)))
        if mode=="assess":
            data = assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
