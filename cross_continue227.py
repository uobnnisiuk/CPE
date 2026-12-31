"""Controlled historical continuations. No private decisions are inputs to run()."""
from contextlib import ExitStack
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from cpe.plant import Guard, Ledger, Plant, audit, decode, encode, read, require, save_new, version
from cpe.studio import runtime
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


class Matched:
    """Re-use only identical paid calls on this order. Charge every slot."""
    def __init__(self, mode, records, stack, prior):
        self.device = runtime.adapter(mode)
        self.profile = self.device.profile
        self.records = records
        self.stack = stack
        self.prior = prior
        self.meter = []
        self.live = None
        self.seed = runtime.OPERATING[mode][2]

    def count(self,message,timeout):
        seed = self.seed+len(self.meter)
        self.entry = next((c for c in self.records if c["state"]=="ok" and
                           c["seed"]==seed and c["message"]==message and c["maximum"]==1600),None)
        self.meter.append(version(self.entry) if self.entry else None)
        if self.prior is not None:
            return self.prior.count(message,timeout)
        if self.entry:
            return self.entry["count"]
        if self.live is None:
            self.live = self.stack.enter_context(self.device)
        return self.live.count(message,timeout)

    def generate(self,message,limit,seed,timeout):
        require(limit==1600 and seed==self.seed+len(self.meter)-1,"different budget")
        if self.prior is not None:
            result = self.prior.generate(message,limit,seed,timeout)
        elif self.entry:
            result = self.entry["response"]
        else:
            result = self.live.generate(message,limit,seed,timeout)
        require(result["prompt"]==version(self.device.prompt(message)) and result["seed"]==seed
                and (not self.entry or result==self.entry["response"]),"unmatched answer")
        return result


def branch(mode,order,records,prior):
    start = monotonic_ns()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        root = Path(tmp)
        save_new(root/"input.json",encode(order))
        db = Ledger(Plant(root),"job")
        guard = Guard(db,runtime.Sources(root))
        guard.deadline = start/1e9 + runtime.allocation(mode)["seconds"]
        device = runtime.adapter(mode)
        recorded = prior["events"] if prior is not None else None
        tape = runtime.Transcript(device.profile,recorded,adapter=device) if recorded is not None else None
        matched = Matched(mode,records,stack,tape)
        cell = runtime.Studio(guard,matched,mode)
        stats = runtime.execute(cell,order,recorded)
        guard.check()
        db.seal()
        audit(db.path)
        book = decode(read(db.path/"g3.json"))["material"]
        require(book and not (tape and tape.rows),"incomplete job")
        events = [e for e in map(decode,read(db.path/"events.jsonl").splitlines())
                  if e["event"] in ("Inference","Tool")]
    wall = monotonic_ns()-start
    if prior is not None:
        wall = prior["wall_ns"]
        for e,f in zip(events,recorded,strict=True):
            e["details"]["elapsed_ns"] = f["details"]["elapsed_ns"]
    require(wall>=stats["inference_ns"],"clock")
    graph = Lineage(**book["trial_graph"])
    graph.check()
    row = dict(mode=mode,events=events,wall_ns=wall,stats=stats,material=version(book),
               from_receipt=matched.meter,subjects=[n["value"] for n in ordered(graph)
                                                    if n["kind"]=="subject"],
               steps=[dict(proposal=d["number"],call=d["calls"],active=d["selected"],
                           plan=d["plan"],public=d["trace"]["passed"],body=version(d["text"]))
                      for d in book["attempts"]])
    require(prior is None or encode(row)==encode(prior),"replay drift")
    return row,book


def run(path,prior=None,private=None):
    if private:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
    scan = decode(read(Path("records/e227/opportunity.json")))["rows"]
    rows,grades = {},{}
    for key,prior_run in sorted(scan.items()):
        boundary = prior_run["evidence"]
        if boundary.get("reason")!="complement":
            continue
        era,job,arm = key.split("/")
        root = Path("records")/era
        order,original,calls = receipts(root,arm,job)
        saved = list(calls)
        if era=="e226":
            known = decode(read(Path("records/e227/known.json")))[arm]["branches"]
            saved += [e["details"] for b in known.values() for e in b["call"].get("events",[])
                      if e["event"]=="Inference"]
        prefix = boundary["prefix"]
        if private:
            tests = decode(snapshot(private/era/"exam",decode(read(root/"results.json"))["criteria"])
                           [job+".exam.json"])
            before = [outcomes(order,d["text"],tests) for d in original["attempts"][:prefix]]
            held = before[original["attempts"][prefix-1]["selected"]-1]
            seen = set().union(*before)
        for style in ("redirect","evidence"):
            mode = "base"+style+arm[-1]
            label = era+"-"+job+"-"+mode
            file = path/label
            previous = prior[label] if prior is not None else decode(read(file)) if file.exists() else None
            if prior is not None:
                require(type(previous) is dict and type(previous.get("events")) is list,"missing record")
            row,book = branch(mode,order,saved,previous)
            require([d["text"] for d in book["attempts"][:prefix]]==
                    [d["text"] for d in original["attempts"][:prefix]],"prefix changed")
            if previous is None:
                save_new(file,encode(row))
                print(label,row["stats"]["calls"],row["from_receipt"].count(None),flush=True)
            rows[label] = row
            if private:
                hits = [outcomes(order,d["text"],tests) for d in book["attempts"]]
                final = hits[book["attempts"][-1]["selected"]-1]
                grades[label] = dict(prefix=prefix,held=len(held),prior_union=len(seen),
                    old=len(outcomes(order,original["current"],tests)),
                    proposed=[len(v) if v is not None else None for v in hits],
                    selected=len(final),gained=len(final-held),lost=len(held-final),new=len(final-seen))
    require(prior is None or prior==rows,"coverage")
    return grades if private else rows


if __name__=="__main__":
    action,file,*args = sys.argv[1:]
    path = Path(file)
    if action=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"continuation.json",encode(run(path)))
    else:
        require(action in ("check","assess"),"action")
        prior = decode(read(path))
        require(type(prior) is dict,"diagnostic records")
        sys.stdout.buffer.write(encode(run(path.parent,prior,Path(args[0]) if action=="assess" else None)))
