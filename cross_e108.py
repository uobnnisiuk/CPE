"""Paired diagnostic on E108, never a way to substitute a different shipment."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns
import sys
from zipfile import ZipFile

from cpe.plant import (Halt, Plant, Guard, Ledger, audit, decode, digest, encode, read,
                       require, save_new, version)
from cpe.studio import instruments as io
from cpe.studio.runtime import Sources, Studio, Local, Transcript
from cpe.studio.work import content
from cpe.studio.workshop import excerpt

BASE = Path("records/e108")
ROOT = Path("records/e111")
TARGET = ROOT/"diagnostic.json"


def conditions(key):
    records = decode(read(BASE/"results.json"))
    archive = BASE/"pivot.zip"
    require(digest(read(archive))==records["archives"]["pivot"],"wrong recording")
    with ZipFile(archive) as z:
        raw = z.read(key+"/input.json")
        prefix = key+"/runs/job/"
        m = decode(z.read(prefix+"g3.json"))["material"]
        calls = [e["details"] for e in map(decode,z.read(prefix+"events.jsonl").splitlines())
                 if e["event"]=="Inference"]
    a,probe,b = calls[:3]
    require([i["seed"] for i in (a,probe,b)]==[71,72,73] and
            a["maximum"]==b["maximum"]==840 and b["node"]=="alternative","wrong prefix")
    reading, = [n["value"]["result"] for n in m["trial_graph"]["nodes"].values()
                if n["kind"]=="measurement"]
    source = excerpt(m["workspace"]["shelf"]["a.py"],3200)
    observation = excerpt(io.compact(reading),1900)
    full = b["message"]["text"]
    suffix = source+"\n"+observation
    require(full.startswith(a["message"]["text"]) and full.endswith(suffix),"experiment binding")
    header = full[:-len(suffix)]
    plans = {"direct73":(a["message"],73),"both71":(b["message"],71),
             "program73":(dict(b["message"],text=header+source+"\n[observation withheld]"),73),
             "observation73":(dict(b["message"],text=header+"[program withheld]\n"+observation),73)}
    return raw,plans,{"direct71":m["first"],"both73":m["attempts"][1]["text"]}


def trial(raw, name, plan, record=None, *, record_unusable=False, maximum=840, assemble=None, projection=None, arm=None):
    msg, seed = plan
    order = io.validate(decode(raw))
    start = monotonic_ns()
    if arm is not None:
        from cpe.studio.comparison import Comparison
        methods = ("basetrans","midtrans","largetrans") if projection else ("baseunit","midunit","largeunit")
        require(arm in methods, "capacity diagnostic")
        local = Comparison(arm)
    else:
        local = Local("q40-8k")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        plant = Plant(root)
        save_new(root/"input.json",raw)
        db = Ledger(plant,"probe")
        guard = Guard(db,Sources(root))
        guard.deadline = monotonic()+(1500 if arm else 300)
        def collect(model):
            cell = Studio(guard,model,arm or ("translate" if projection else "pivot"))
            cell.seed = seed
            db.put("L4","objective",dict(scope="diagnostic only",source=version(order),seed=seed,
                                          settings=model.profile,condition=name))
            with guard.commit("L3","replay production context subset"):
                db.send("control","L3","L2","Execute",condition=name,inputs=version(msg))
            response = cell.complete("L1","diagnostic",msg,maximum)
            try:
                if projection:
                    product = projection(cell,response)
                else:
                    product = content(response,order) if assemble is None else assemble(response)
            except Halt as exc:
                if not record_unusable or str(exc)!="unusable draft":
                    raise
                product = ""  # technical failure, retain the receipt, never resample
            require(cell.totals["calls"]==1,"unexpected additional inference")
            data = dict(product=product,public=io.incident(order,product),
                        input=cell.totals["input_tokens"],output=cell.totals["output_tokens"])
            db.put("L3","summary",data)
            db.put("L4","decision",dict(status="research only"))
            return data
        if record is None:
            with local as model:
                data = collect(model)
        else:
            replay = Transcript(local.profile,record["events"],adapter=local)
            data = collect(replay)
            require(not replay.rows,"unused answer")
        guard.check()
        db.seal()
        audit(db.path)
        events = list(map(decode,read(db.path/"events.jsonl").splitlines()))
        duration = monotonic_ns()-start
        if record is not None:
            for event,stored in zip(events,record["events"],strict=True):
                if event["event"] in ("Inference","Tool"):
                    event["details"]["elapsed_ns"] = stored["details"]["elapsed_ns"]
            duration = record["wall_ns"]
        require(duration>=sum(e["details"]["elapsed_ns"] for e in events
                              if e["event"]=="Inference"),"clock")
        return dict(seed=seed,events=events,wall_ns=duration,**data)


def sample(existing=None):
    outcomes = {}
    for key in sorted(decode(read(BASE/"results.json"))["arms"]["pivot"]):
        raw, plans, _ = conditions(key)
        outcomes[key] = {name:trial(raw,name,p,existing[key][name] if existing else None)
                         for name,p in plans.items()}
    return outcomes


def assess(directory, results, prepare):
    from studio_evidence import label, opinions, snapshot
    pins = decode(read(BASE/"results.json"))["criteria"]
    exam = directory/"exam"
    docs = snapshot(exam,pins)
    cases, keys = {}, {}
    for key, arms in results.items():
        raw,_,old = conditions(key)
        names = {}
        for name, text in {**old,**{k:v["product"] for k,v in arms.items()}}.items():
            token = label(key,raw,text,pins)
            cases[token] = dict(input=decode(raw),product=text,rubric=docs[key+".exam.md"].decode())
            names[name] = token
        keys[key] = names
    if prepare:
        save_new(directory/"blind.json",encode(cases))
        return
    display = {}
    votes = opinions(exam,display=display)
    require(display==cases,"blind record")
    rows = {}
    for key,labels in keys.items():
        rows[key] = {}
        for name,k in labels.items():
            text = cases[k]["product"]
            passed = io.incident(cases[k]["input"],text)["verdict"]=="Pass"
            yes = sum(r[k]["accept"] for r in votes)
            rows[key][name] = dict(product=digest(text.encode()),technical=passed,votes=yes,
                                   qualified=passed and yes==2)
    return dict(orders=rows,anonymous=len(cases),votes=list(map(version,votes)))


if __name__=="__main__":
    action = sys.argv[1]
    require(action in ("produce","check","grade"),"diagnostic mode")
    if action=="produce":
        require(not TARGET.exists(),"fresh path required")
        save_new(TARGET,encode(sample()))
    results = decode(read(TARGET))
    require(results==sample(results),"diagnostic replay")
    if action!="check" or len(sys.argv)>2:
        report = assess(Path(sys.argv[2]),results,action=="produce")
        path = ROOT/"diagnostic-votes.json"
        if action=="grade":
            save_new(path,encode(report))
        if action!="produce":
            require(report==decode(read(path)),"diagnostic assessment")
    print("Verified E108 diagnostic responses")
