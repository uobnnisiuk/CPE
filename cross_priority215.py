"""One-step historical intervention. No answer reuse after a change in the request."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, instruments, workshop
from cpe.studio.runtime import allocation
from cpe.studio.work import content
from cross_capacity211 import trial
from study_outcome import receipts


def branches():
    history = decode(read(Path("records/e215/transfer.json")))["history"]
    for label,row in history.items():
        for e in row["evidence"]:
            if e["number"]==1:
                if e["automatic"]:
                    yield label,"automatic",e
                elif e["direction"]["provider"]!=e["old"]:
                    yield label,"priority",e


def branch(label,kind,e,size,saved,checkpoint=None):
    era,key,s = label.split("-")
    order,book,calls = receipts(Path("records")/era,"baseunit"+s,key)
    d,control = book["attempts"][:2]
    # Canonical JSON sorts object keys. The live join uses source order.
    units = branching.files(d["text"],d["trace"]["calls"])
    require(units==d["units"],"source binding")
    d = dict(d,units=units)
    reference,old = calls[:2]
    require(d["selected"]==1 and control["plan"]["target"]==e["old"],"baseline target")
    meter = Counter()
    cell = SimpleNamespace(style="compose",mode="isolateunit",
                           inference_limits=dict(allocation("basecompose"+s),calls=2),totals=meter)
    sample = {}

    def infer(node,role,msg,maximum):
        require(role=="L1" and maximum==1600,"changed budget")
        if not meter["calls"]:
            require((node,msg,maximum)==(reference["node"],reference["message"],reference["maximum"]),
                    "different initial request")
            reply = reference["response"]
        else:
            require(kind=="priority" and meter["calls"]==1 and old["seed"]==reference["seed"]+1
                    and old["maximum"]==maximum and node==old["node"]=="retry","next activity")
            name = e["direction"]["provider"]
            head = msg["start"]
            require(head=="def "+name+"(xs):\n" and old["message"]!=msg,"same request")
            def assemble(answer):
                body = content(answer if answer.lstrip().startswith(head.rstrip()) else head+answer,order)
                return content(workshop.combine(d,name,body),order)
            start = cpu()
            call = trial(encode(order),label,(msg,old["seed"]),saved and saved["call"],
                         record_unusable=True,maximum=maximum,assemble=assemble,arm=size+"unit")
            elapsed = saved["cpu_ns"] if saved else cpu()-start
            require(elapsed>0,"duration")
            sample.update(call=call,cpu_ns=elapsed)
            if not saved and checkpoint:
                save_new(checkpoint,encode(sample))
            reply, = [x["details"]["response"] for x in call["events"] if x["event"]=="Inference"]
        meter.update(calls=1,input_tokens=reply["input"],output_tokens=reply["output"])
        return reply["text"]

    def exercise(text):
        meter.update(tools=1)
        return instruments.incident(order,text)

    out = workshop.run(cell,order,infer,None,exercise)
    initial,*later = out["attempts"]
    require(initial["text"]==d["text"] and initial["screen"]==d["screen"],"changed draft")
    if kind=="priority":
        require(meter["calls"]==2 and (not later or later[0]["text"]==sample["call"]["product"]),
                "local change")
    else:
        require(meter["calls"]==1 and len(later)==1,"unexpected extra activity")
    activity = [n["value"] for n in out["trial_graph"]["nodes"].values()
                if n["kind"] in ("dependency-order","automatic")]
    return dict(sample,kind=kind,activity=activity,order=version(order),meter=dict(meter),
                proposed=later,selected=out["current"],prior=version(d["text"]),
                control=version(control["text"]))


def collect(root,archive=None):
    rows = {}
    for label,kind,e in branches():
        for size in (["base","large"] if kind=="priority" else ["none"]):
            k = label+"-"+size
            path = root/k
            saved = archive[k] if archive is not None else decode(read(path)) if path.exists() else None
            checkpoint = root/(k+".call")
            previous = saved or (decode(read(checkpoint)) if checkpoint.exists() else None)
            rows[k] = branch(label,kind,e,size,previous,checkpoint)
            if not saved:
                save_new(path,encode(rows[k]))
                print(k,rows[k]["meter"],flush=True)
    require(archive is None or archive==rows,"replay")
    return rows


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    measured = {}
    for k,r in rows.items():
        era,key,s,_ = k.split("-")
        root = Path("records")/era
        order,book,_ = receipts(root,"baseunit"+s,key)
        criteria = decode(read(root/"results.json"))["criteria"]
        cases = decode(snapshot(private/era/"exam",criteria)[key+".exam.json"])
        def score(text):
            ids = outcomes(order,text,cases)
            return None if ids is None else len(ids)
        d,control = book["attempts"][:2]
        measured[k] = dict(prior=score(d["text"]),control=score(control["text"]),
                           proposed=[score(a["text"]) for a in r["proposed"]],
                           selected=score(r["selected"]))
    return measured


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
