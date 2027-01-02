"""Audit all eligible and noneligible starts. Use only the sealed archives.
Logical costs include the first stage once on each path. Physical costs charge
the warm-up and duplicate inspections, but no inference for prefix playback.
"""
from pathlib import Path
import sys
from zipfile import ZipFile
from tempfile import TemporaryDirectory
from bench_playbook import cohort, extract
from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import construct, runtime, salvage
from studio_evidence import campaigns, criteria, snapshot
from study_fork274 import signature
from study_flow270 import flow
from study_omit266 import score
from study_outcome import receipts
from study_use272 import use


def counts(rows):
    calls = [e["details"] for e in rows if e["event"]=="Inference"]
    tools = [e["details"] for e in rows if e["event"]=="Tool"]
    return dict(calls=len(calls), tools=len(tools),
        input_tokens=sum(c.get("count",0) if c["state"]=="fault" else
                         c.get("response",{}).get("input",0) for c in calls),
        output_tokens=sum(c.get("maximum",0) if c["state"]=="fault" else
                          c.get("response",{}).get("output",0) for c in calls),
        inference_ns=sum(c["elapsed_ns"] for c in calls),test_ns=sum(t["elapsed_ns"] for t in tools))


def total(a,b,sign=1):
    require(a.keys()==b.keys(),"cost dimensions")
    row = {k:a[k]+sign*b[k] for k in a}
    require(min(row.values())>=0,"negative charge")
    return row


def reason(o,drafts,calls):
    if not drafts or drafts[0]["plan"]["route"]!="assemble":
        return "no assembly"
    if drafts[0]["units"]:
        return "assembly observed" if salvage.observed(drafts[0]) else "layout only or partial"
    if len(drafts)<2 or drafts[1]["plan"]["route"]!="reclaim":
        return "no recovery"
    d = drafts[1]
    if not salvage.observed(d):
        return "recovery not fully observed"
    if d["selected"]==2:
        return "recovery adopted"
    if not construct.recovered_task(o,drafts[0],drafts[:2]):
        return "no unaffected peer"
    if d["calls"]==len(calls):
        return "no continuation"
    return "paired"


def trace(root,m,k,point):
    o,book,calls = receipts(root,m,k)
    with ZipFile(root/(m+".zip")) as archive:
        ticket = decode(archive.read(k+".json"))
        path = k+"/runs/job/"
        events = list(map(decode,archive.read(path+"events.jsonl").splitlines()))
        stats = decode(archive.read(path+"summary.json"))
        raw = archive.read(k+"/input.json")
    costs = counts(events)
    require(all(stats[t]==v for t,v in costs.items()),"ledger costs")
    costs.update(wall_ns=ticket["elapsed_ns"])
    drafts = book["attempts"] if book else []
    why = reason(o,drafts,calls)
    require((why=="paired")==bool(point),"missing or spurious reservation")
    # The live server is not yet in RUSAGE_CHILDREN at the decision.
    # Use CPU readings only after the server has exited and been reaped.
    result = dict(reason=why,total=costs,status=stats["status"],process_cpu_ns=ticket["cpu_ns"],
                  production_ns=ticket["production_ns"],
                  course=flow(o,book,calls) if book else None)
    if point:
        h = drafts[:2]
        n = h[-1]["calls"]
        i = next(j for j,e in enumerate(events) if e["event"]=="Inference"
                 and e["details"]["number"]==n+1)
        earlier = events[:i]
        prior = counts(earlier)
        lim = runtime.allocation(m)
        left = dict(calls=lim["calls"]-prior["calls"],tools=lim["tools"]-prior["tools"]-1,
                    output=lim["output"]-prior["output_tokens"],
                    tokens=lim["tokens"]-prior["input_tokens"]-prior["output_tokens"])
        require(point["state"]==signature(raw,m,h,earlier,left) and
                prior["tools"]==h[-1]["tools"] and left["calls"]>=1 and left["tools"]>=1
                and left["tokens"]>=lim["context"] and left["output"]>=1600
                and ticket["trial_ns"][1]<=point["wall_ns"]<ticket["production_ns"]
                and calls[n]["maximum"]==1600 and calls[n]["node"]=="retry","cut mismatch")
        prior.update(wall_ns=point["wall_ns"])
        result.update(prefix=prior,tail=total(costs,prior,-1),
                      subsequent=[dict(node=c["node"],seed=c["seed"],limit=c["maximum"],
                                  local=c["message"].get("start")) for c in calls[n:]])
    return result,(o,book,calls)


def report(root,exam=None):
    source = Path("examples")/root.name
    saved = decode(read(root/"comparison.json"))
    points = saved["points"]
    mode, = decode(read(source/"manifest.json"))["modes"]
    anchor = "baseanchor"+mode[-1]
    _,orders = cohort(source,[mode])
    pins = criteria(source,orders)
    suits = snapshot(exam,pins) if exam else None
    keys = [k for k in orders if points["points/"+k+".json"]]
    require(keys==saved["keys"] and set(points)==({"points/"+k+".json" for k in orders} |
            {"restore/"+k+"/"+k+".json" for k in keys}) and
            {p.name for p in (root/"forks").glob("*")}==set(keys),"branch scope")
    rows = {}
    budget = None
    cpu = 0
    for k,raw in orders.items():
        base,(o,old,first) = trace(root,mode,k,points["points/"+k+".json"])
        cpu += base["process_cpu_ns"]
        pair = {"primary":base}
        expense = base["total"]
        if suits:
            tests = decode(suits[k+".exam.json"])
            pair = {"primary":score(o,old,tests) if old else None}
        if k in keys:
            sub = Path("forks")/k
            _,part = cohort(source/sub,[anchor])
            require(part=={k:raw} and criteria(source/sub,part)=={k+".exam.json":pins[k+".exam.json"]},
                    "different commission or exam")
            branch,(other,new,second) = trace(root/sub,anchor,k,points["restore/"+k+"/"+k+".json"])
            require(points["points/"+k+".json"]["state"]==points["restore/"+k+"/"+k+".json"]["state"]
                    and branch["production_ns"]-branch["prefix"]["wall_ns"]+base["prefix"]["wall_ns"]
                    <=runtime.allocation(anchor)["seconds"]*10**9,"reconstruction or time drift")
            cpu += branch["process_cpu_ns"]
            match = use(o,old,first,new,second)
            require(o==other and match["source"] and match["source"]["matched"],"different prefix")
            edit = match["source"]["linked"]
            if edit and not edit["observed"]:
                edit["lost"] = edit["added"] = None
            # Re-executed public tools count twice in actual spend. Replay does not
            # incur inference tokens. Its elapsed time remains in the measured cost.
            cold = dict(branch["prefix"],calls=0,input_tokens=0,output_tokens=0,inference_ns=0)
            logical = total(base["prefix"],branch["tail"])
            expense = total(expense,total(cold,branch["tail"]))
            if suits:
                pair["alternative"] = score(o,new,tests)
            else:
                pair.update(transition=match,alternative=dict(cold=cold,tail=branch["tail"],
                            process_cpu_ns=branch["process_cpu_ns"],
                            total=logical,subsequent=branch["subsequent"],status=branch["status"],
                            course=branch["course"]))
        rows[k] = pair
        budget = total(budget,expense) if budget else expense
    require(saved["elapsed_ns"]>=budget["wall_ns"],"elapsed time")
    return rows if suits else dict(orders=rows,actual=budget,process_cpu_ns=cpu,elapsed_ns=saved["elapsed_ns"])


def known(root,live=None):
    """Seal/replay both known ledgers with the standard campaign checks, no dispatch."""
    for path in (Path("."),Path("forks/q2")):
        source = Path("examples/e274")/path
        mode, = decode(read(source/"manifest.json"))["modes"]
        _,orders = cohort(source,[mode])
        dest = root/path
        if live:
            dest.mkdir(exist_ok=True,parents=True)
            loc = live/("live" if path==Path(".") else path)
            _,archives = campaigns(source,loc,{})
            save_new(dest/"campaign.json",read(loc/"campaign.json"))
            save_new(dest/(mode+".zip"),archives[mode])
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            save_new(p/"campaign.json",read(dest/"campaign.json"))
            extract(read(dest/(mode+".zip")),p/mode,orders)
            campaigns(source,p,{})


if __name__=="__main__":
    action,name,*extra = sys.argv[1:]
    root = Path(name)
    if action=="seal":
        live = Path(extra[0])
        known(root,live)
        save_new(root/"comparison.json",read(live/"comparison.json"))
    else:
        require(action=="report","action")
        if root.name=="e274":
            known(root)
        sys.stdout.buffer.write(encode(report(root,*map(Path,extra))))
