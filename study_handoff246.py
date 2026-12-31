"""Trace a proposed change of responsibility and retain its public evidence."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import Halt,decode,encode,read,require,version
from cpe.studio import construct,salvage,shape
from cpe.studio.lineage import Lineage
from study_preservation229 import describe,receipts,replay
from study_routes240 import record
from study_workshop import ordered


def decision(order,book,calls):
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    result = []
    completed = 0
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="retention":
            completed += 1
        if kind!="handoff":
            continue
        require(not result and completed and v["active"]==drafts[completed-1]["selected"],
                "repeated or inactive job")
        d = drafts[v["active"]-1]
        proof = shape.handoff(order,d)
        slot = v["slot"]
        require(proof and 1<slot<=len(calls) and d["calls"]<slot and
                all(ref in node["parents"] for ref in [d["decision"],*d["sources"].values()]),
                "missing prior observation")
        for name,ref in d["sources"].items():
            require(graph.get(ref)["value"]==dict(name=name,text=d["units"][name]),"old source")
        msg = shape.prepare(order,d,proof)
        call = calls[slot-1]
        require(v==dict(active=d["number"],instead=construct.frontier(order,d)[0],slot=slot,
                        message=version(msg),evidence=proof)
                and call["message"]==msg and call["node"]=="retry","different intervention")
        scope, = [n for n in graph.nodes.values()
                  if n["kind"]=="scope" and version(node) in n["parents"]]
        reply = call["response"]["text"]
        require(scope["value"]["message"]==version(msg) and scope["value"]["response"]==version(reply)
                and scope["value"]["base"]==d["candidate"],"unbound reply")
        item = dict(v,base=version(d["text"]),after_trial=completed,proposal=None)
        result.append(item)
        try:
            source = shape.attach(order,d,reply)
        except Halt as exc:
            require(str(exc)=="unusable draft" and
                    any(n["kind"]=="discard" and version(scope) in n["parents"]
                        for n in graph.nodes.values()),"missing rejection")
            continue
        p = drafts[completed]
        require(p["text"]==source and p["base"]==d["number"] and p["calls"]==slot
                and p["plan"]["route"]=="handoff" and
                version(scope) in graph.get(p["candidate"])["parents"],"wrong handoff")
        accepted = salvage.observed(p) and set(p["trace"]["passed"])>set(d["trace"]["passed"])
        require(p["selected"]==(p["number"] if accepted else d["number"]),"changed retention")
        item.update(proposal=p["number"],assembled=version(source),selected=p["selected"],
                    public=p["trace"]["passed"],observable=salvage.observed(p))
    require(len(result)==sum(c["message"].get("start")==shape.HEADER for c in calls
                            if c["node"]=="retry" and not any(
                                d["plan"]["target"]=="part_1" and d["calls"]==c["number"] for d in drafts))
            and completed==len(drafts),"missing commission")
    return result


def known():
    # Only an identical device, order, seed, upper bound, prompt, and recorded
    # completion permit a matched counterfactual. Never issue another call.
    root = Path("records/e245")
    rows = decode(read(Path("records/e246/known.json")))
    results = {}
    for b in "ab":
        mode = "basereclaim"+b
        with ZipFile(root/(mode+".zip")) as z:
            raw = z.read("q1/input.json")
        plan = record(root,"q1",b,"handoff",controls=("reclaim",))
        order,_,jobs = receipts(root,mode,"q1")
        pair = rows["focus-"+b]["record"]
        receipt, = [e["details"] for e in pair["events"] if e["event"]=="Inference"]
        require(plan["slot"]==2 and plan["missing"]==version(receipt["message"]) and
                all(receipt[k]==jobs[1][k] for k in ("device","seed","operation","maximum","state")),
                "not the prescribed job")
        # Only transport the answer and its measurement to the simulated retry slot.
        local = dict(jobs[1],**{k:receipt[k] for k in ("message","response","count","elapsed_ns")})
        book,trace = replay(raw,"basehandoff"+b,[jobs[0],local])
        job, = decision(order,book,[jobs[0],local])
        require(book["current"]==pair["product"],"different product")
        results[b] = dict(prefix=plan,commission=job,trace=trace,terminal=describe(book))
    return results


def guard():
    # Count all attempts from one baseline per order, not inferred opportunities.
    from collections import Counter
    totals = Counter()
    seen = []
    for era in range(200,246):
        root = Path("records")/("e"+str(era))
        if not (root/"baseunita.zip").exists():
            continue
        for s in "ab":
            mode = "baseunit"+s
            if not (root/(mode+".zip")).exists():
                continue
            with ZipFile(root/(mode+".zip")) as z:
                keys = sorted(n.split("/")[0] for n in z.namelist()
                              if n.count("/")==1 and n.endswith("/input.json"))
            for key in keys:
                order,book,_ = receipts(root,mode,key)
                if order.get("linkage")!="dag/1" or not book:
                    continue
                totals["runs"] += 1
                for d in book["attempts"]:
                    totals["trials"] += 1
                    if not any(c["result"].endswith(" raised=TypeError")
                               for c in d["trace"]["conditions"]):
                        continue
                    totals["type_errors"] += 1
                    option = shape.handoff(order,d)
                    if option:
                        totals["evidence"] += 1
                    seen.append([era,key,s,d["number"],bool(option)])
    return dict(totals=totals,screened=seen)


if __name__=="__main__":
    controls = {f"{era}-{k}-{b}":record(Path("records")/era,k,b,"handoff",controls=("reclaim",))
                for era,k in (("e234","q1"),("e243","q1"),("e245","q2")) for b in "ab"}
    sys.stdout.buffer.write(encode(dict(known=known(),unchanged=controls,coverage=guard())))
