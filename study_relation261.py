"""Sealed histories only. Validate commissions and costs without consulting acceptance."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import crosscheck, instruments, links
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_duties251 import report
from study_outcome import receipts
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune","baserelation")


def fingerprint(c):
    return version({k:c[k] for k in ("operation","device","maximum","message","seed","state","response")})


def inspect(order,book,calls):
    options = crosscheck.changes(order)
    msg = crosscheck.ordering(order,options) if options else None
    drafts = book["attempts"] if book else []
    row = dict(cues=len(crosscheck.clauses(order)),choices=list(options),
               message_bytes=len(msg["text"].encode()) if msg else None,
               eligible_sources=[],checks=[],question=None,repair=None,use=None)
    for d in drafts:
        active = drafts[d["selected"]-1]
        hits = crosscheck.anchors(order,active)
        row["eligible_sources"].append(dict(calls=d["calls"],active=active["number"],
            common=len(hits),public=active["screen"]["verdict"],executable=bool(active["units"])))
    if not book:
        return row
    graph = Lineage(**book["trial_graph"])
    graph.check()
    plan,probe,request = None,None,None
    for node in ordered(graph):
        k,v = node["kind"],node["value"]
        if k=="relation-spec":
            i = v["slot"]
            c = calls[i-1]
            active = drafts[v["active"]-1]
            prior = [d for d in drafts if d["calls"]<i]
            passed = crosscheck.anchors(order,active)
            require(row["question"] is None and msg and passed and prior
                    and prior[-1]["selected"]==active["number"] and active["decision"] in node["parents"]
                    and i<=4 and (i>2 or active["screen"]["verdict"]=="Pass")
                    and c["node"]=="properties" and c["maximum"]==260
                    and msg==c["message"] and version(msg)==v["message"],"question drift")
            claim = links.read_reply(c["response"]["text"],msg["schema"]["properties"])
            if claim and (claim["move"] not in ["none",*options] or claim["quote"] not in crosscheck.clauses(order)):
                claim = None
            require(claim==v["proposal"],"wrong scope")
            expected = crosscheck.relation(order,options,claim,passed)
            probe = active["text"]
            row["question"] = dict(v,seed=c["seed"],reason=expected["reason"],body=version(probe))
        if k=="relation-plan":
            require(probe and plan is None and expected==v,"different plan")
            plan = v
            row["pairs"] = len(plan.get("pairs",[]))
        if k=="relation-check":
            require(probe and plan and len(row["checks"])<2 and plan["api"]==v["api"]
                    and v["source"]==version(probe),"not the observed pair")
            check = instruments.incident(dict(order,api=plan["api"]),probe)
            require(check==v["screen"],"different observation")
            row["checks"].append(dict(body=version(probe),checked=check["checked"],
                failures=[a for a,_ in check.get("failures",[])],verdict=check["verdict"]))
            if len(row["checks"])==1 and check["checked"]==2*row["pairs"] and check.get("failures"):
                request = crosscheck.repair_request(order,plan,claim,check)
            probe = None
        if k=="relation-repair":
            i = v["slot"]
            c = calls[i-1]
            require(request and not row["repair"] and i==row["question"]["slot"]+1
                    and c["node"]=="retry" and c["maximum"]==1600
                    and c["message"]==request and v["message"]==version(request),"commission changed")
            probe = content(c["response"]["text"],order)
            require(v["product"]==probe,"unbound repair")
            row["repair"] = dict(slot=i,seed=c["seed"],body=version(probe),message=v["message"])
        if k=="relation-use":
            d = drafts[v["step"]-1]
            require(not row["use"] and len(row["checks"])==2
                    and row["checks"][-1]["verdict"]=="Pass"
                    and d["plan"]["route"]=="relation" and d["selected"]==v["selected"]
                    and version(d["text"])==row["repair"]["body"]
                    and (d["screen"]["verdict"]=="Pass" or d["number"]!=v["selected"]),
                    "ordinary public gate")
            row["use"] = dict(v,public=d["screen"]["verdict"])
    require(int(bool(row["question"]))==sum(c["node"]=="properties" for c in calls)
            and int(bool(row["use"]))==sum(d["plan"]["route"]=="relation" for d in drafts),
            "missing step")
    return row


def audit(root):
    rows = {}
    for b in "ab":
        mode,control = "baserelation"+b,"basepairwork"+b
        rows[mode] = {}
        for key in decode(read(root/"results.json"))["arms"][mode]:
            order,book,calls = receipts(root,mode,key)
            earlier,_,baseline = receipts(root,control,key)
            require(order==earlier,"order drift")
            row = inspect(order,book,calls)
            n = next((j for j,(x,y) in enumerate(zip(baseline,calls)) if fingerprint(x)!=fingerprint(y)),
                     min(len(baseline),len(calls)))
            row["matched"] = dict(control=control,identical=n,before=len(baseline),after=len(calls),
                                  displaced=[c["node"] for c in baseline[n:]],
                                  actual=[c["node"] for c in calls[n:]])
            rows[mode][key] = row
    return rows


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("report","audit"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
