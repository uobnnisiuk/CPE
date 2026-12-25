"""Post-hoc paired seed diagnostic on the known second-stage work, with no release path."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns
from zipfile import ZipFile

from cpe.plant import Plant, Guard, Ledger, audit, decode, encode, read, require, save_new, version
from cpe.studio import instruments, outline
from cpe.studio.runtime import Sources, Studio, Local, Transcript
from cpe.studio.work import content


def plan(base, mode):
    other = "outline" if mode=="relate" else "relate"
    outcomes = decode(read(base/"results.json"))
    def load(key):
        archive = base/(key+".zip")
        from cpe.plant import digest
        require(digest(read(archive))==outcomes["archives"][key],"changed recording")
        with ZipFile(archive) as z:
            raw = z.read("writing/input.json")
            m = decode(z.read("writing/runs/job/g3.json"))["material"]
            events = map(decode,z.read("writing/runs/job/events.jsonl").splitlines())
            calls = [e["details"] for e in events if e["event"]=="Inference"]
            return raw,m,calls
    raw,m,calls = load(mode)
    raw2,_,alternate = load(other)
    require(raw==raw2,"order mismatch")
    finding = m["attempts"][1]["development"]["finding"]
    dep = finding.get("dependency")
    condition = m["trial_graph"]["nodes"][dep]["value"] if dep else None
    require(bool(dep)==(mode=="relate"),"condition inactive")
    expected = [c["message"] for c in calls if c["node"]=="address"]
    seeds = [c["seed"] for c in alternate if c["node"]=="address"]
    require(len(expected)==len(seeds)==len(finding["questions"])==5 and
            seeds==list(range(seeds[0],seeds[0]+5)), "scope changed")
    return raw, finding["questions"],condition,expected,seeds


def run(base,mode,record=None):
    raw,jobs,condition,expected,seeds = plan(base,mode)
    order = instruments.validate(decode(raw))
    start = monotonic_ns()
    local = Local("q40")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        plant = Plant(root)
        save_new(root/"input.json",raw)
        db = Ledger(plant,"probe")
        guard = Guard(db,Sources(root))
        guard.deadline = monotonic()+900
        def collect(model):
            cell = Studio(guard,model,mode)
            cell.seed = seeds[0]
            db.put("L4","objective",dict(scope="diagnostic only",source=version(order),seeds=seeds,
                                         settings=model.profile,mode=mode))
            parts = []
            def infer(node,role,msg,limit):
                require(msg==expected[len(parts)] and node=="address" and role=="L1" and limit==160,
                        "unexpected request")
                with guard.commit("L3","repeat recorded address"):
                    db.send("control","L3","L2","Execute",mode=mode,index=len(parts),inputs=version(msg))
                # XRI takes the same boundary lock to charge each call.
                return cell.complete(role,node,msg,limit)
            for i in range(len(jobs)):
                parts.append(outline.answer(order,jobs,i,infer,condition))
            require(cell.totals["calls"]==5,"unexpected additional inference")
            lines = [p["text"] for p in parts if p]
            product = content("\n".join(lines),order) if lines else ""
            data = dict(product=product,public=instruments.incident(order,product),
                        calls=cell.totals["calls"],input=cell.totals["input_tokens"],
                        output=cell.totals["output_tokens"])
            db.put("L3","summary",data)
            db.put("L4","decision",dict(status="research only"))
            return data
        if record is None:
            with local as model:
                data = collect(model)
        else:
            replay = Transcript(local.profile,record["events"])
            data = collect(replay)
            require(not replay.rows,"unused answer")
        guard.check()
        db.seal()
        audit(db.path)
        events = list(map(decode,read(db.path/"events.jsonl").splitlines()))
        duration = monotonic_ns()-start
        if record is not None:
            originals = record["events"]
            require(len(events)==len(originals),"event count")
            for event,stored in zip(events,originals,strict=True):
                if event["event"]=="Inference":
                    event["details"]["elapsed_ns"] = stored["details"]["elapsed_ns"]
            duration = record["wall_ns"]
        require(duration>=sum(e["details"]["elapsed_ns"] for e in events
                              if e["event"]=="Inference"), "clock")
        return dict(seeds=seeds,events=events,wall_ns=duration,**data)


if __name__=="__main__":
    base = Path("records/e91")
    target = base/"cross.json"
    modes = ("outline","relate")
    if sys.argv[1:]==["run"]:
        require(not target.exists(), "use a fresh checkout without previous diagnostic")
        save_new(target,encode({m:run(base,m) for m in modes}))
    records = decode(read(target))
    require(records=={m:run(base,m,records[m]) for m in modes},"replay")
    print("Verified two sets of five diagnostic responses")
