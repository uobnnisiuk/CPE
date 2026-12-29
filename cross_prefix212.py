"""One changed inference at every differing historical request. Never resume past it."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import composition, links, workshop
from cpe.studio.work import content
from cross_capacity211 import trial
from study_coverage212 import ROOT
from study_outcome import receipts


def prepare(label,entry):
    era,key,s = label.split("-")
    order,b,calls = receipts(Path("records")/era,"baseunit"+s,key)
    pos = entry["shared"]["calls"]
    ds = b["attempts"]
    d = ds[ds[pos-1]["selected"]-1]
    call = calls[pos]
    job,record,msg = composition.plan(order,d,ds[pos]["plan"]["target"],call["message"])
    require(record["message"]==entry["message"] and record["action"]==entry["kind"]
            and ds[pos]["base"]==d["number"],"different intervention")
    def assemble(reply):
        if record["action"]=="select":
            key = (links.read_reply(reply,["choice"]) or {}).get("choice")
            edit = record["choices"].get(key)
            if not edit:
                return d["text"]
            body = composition.render(job,edit)
        else:
            head = msg["start"]
            body = content(reply if reply.lstrip().startswith(head.rstrip()) else head+reply,order)
        return content(workshop.combine(d,job["target"],body),order)
    return order,record,msg,call["seed"],assemble,d,ds[pos]


def collect(root,archive=None):
    joint = decode(read(ROOT/"joint.json"))
    rows = {}
    for label,entry in decode(read(ROOT/"prefix.json")).items():
        if entry["kind"] not in ("select","write"):
            continue
        order,plan,msg,seed,assemble,base,original = prepare(label,entry)
        name = label
        reused = (plan==joint["plan"] and seed==joint["base"]["call"]["seed"])
        path = root/label
        known = archive[label] if archive is not None else decode(read(path)) if path.exists() else None
        if reused:
            known = joint["base"]
            name = "base"
        start = cpu()
        call = trial(encode(order),name,(msg,seed),known and known["call"],record_unusable=True,
                     maximum=entry["maximum"],assemble=assemble,arm="baseunit")
        elapsed = known["cpu_ns"] if known else cpu()-start
        require(elapsed>0,"missing measurement")
        rows[label] = dict(cpu_ns=elapsed,call=call,reused=reused,plan=plan,prior=version(base["text"]),
                           control=version(original["text"]))
        if not known:
            save_new(path,encode(rows[label]))
            print(label,call["input"],call["output"],flush=True)
    require(archive is None or rows==archive,"archive drift")
    return rows


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for label,entry in decode(read(ROOT/"prefix.json")).items():
        if label not in data:
            continue
        era,key,_ = label.split("-")
        order,_,_,_,_,base,control = prepare(label,entry)
        bank = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        cases = decode(bank[key+".exam.json"])
        def score(text):
            ids = outcomes(order,text,cases)
            return len(ids) if ids is not None else None
        rows[label] = dict(prior=score(base["text"]),control=score(control["text"]),
                           proposed=score(data[label]["call"]["product"]))
    return rows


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
