"""Post-production linkage audit. Run studio_evidence check at the producing tag first."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from cpe.studio import discovery, instruments as io, partial, prototypes
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from studio_evidence import candidates
from study_e77 import check_offsets, curve, measure
from study_freedom import summarize


def assembly(order, g, root, prior, item, calls, tools, *, hide_values=False):
    d = item["development"]
    link = g.get(d["assembly"])
    q = g.get(link["parents"][0])
    action = d["finding"]["action"]
    scope, = [c["message"] for c in calls if c["node"]=="scope"]
    if "development" in prior and not prior["development"]["lease"]:
        require("reuse" not in scope["schema"]["properties"]["action"]["enum"],
                "retired experiment offered again")
    require(q["kind"]=="question" and q["parents"]==[root,prior["decision"]]
            and q["value"]=={k:d["finding"][k] for k in ("action","question","method")}
            and link["kind"]=="assembly" and link["value"]==dict(
                references=d["refs"],output=version(item["text"])), "unbound investigation")
    origin = d["origin"]
    readings = [t for t in tools if t["device"]=="prototype/1"]
    snapshots = [t for t in tools if t["device"]=="scratch-search/1"]
    projection = d["finding"].get("projection")
    extra = d["finding"].get("projection_record")
    require(len(readings)==int(action=="new") and not (extra and projection)
            and len(snapshots)==int(bool(projection or extra)), "unmetered experiment")
    table = None
    payload = None
    status = None
    if origin:
        evidence = d["finding"].get("table")
        extras = [evidence] if evidence and evidence!=origin else []
        if d["finding"].get("interpretation"):
            extras.append(link["parents"][-1])
        require(link["parents"][1:]==[origin]+extras,"missing dependency")
        result = g.get(origin)
        report = result["value"]
        proto = g.get(result["parents"][0])
        program = proto["value"]
        status = report["status"]
        require(proto["kind"]=="prototype" and result["kind"]=="measurement"
                and report["contract"]==version(order) and report["artifact"]==version(program),
                "scope violation")
        if extra:
            observed = g.get(extra)
            projected = g.get(observed["parents"][0])
            plan = partial.instrument(program)
            require(action=="new" and plan and observed["kind"]=="measurement"
                    and projected["parents"]==[origin] and projected["value"]==plan["source"]
                    and observed["value"]==partial.report(order,plan["source"],snapshots[0]["result"]),
                    "different projected table")
        if action=="new":
            initial = report
            if projection:
                previous = g.get(projection["previous"])
                original = g.get(previous["parents"][0])
                initial = previous["value"]
                require(previous["kind"]=="measurement" and initial["status"]=="unavailable"
                        and initial["contract"]==version(order) and initial["artifact"]==version(original["value"])
                        and original["parents"]==link["parents"][:1] and proto["parents"]==[projection["previous"]],
                        "detached projection")
                plan = partial.instrument(original["value"])
                require(plan and program==plan["source"] and projection["through"]==plan["through"]
                        and plan["table"]==projection["table"]
                        and partial.report(order,program,snapshots[0]["result"])==report,
                        "different partial computation")
            else:
                require(proto["parents"]==link["parents"][:1],"different input")
            require(readings[0]["result"]==initial and status==d["finding"]["status"],"different observation")
        else:
            prev = prior["development"]
            require(action=="reuse" and prev["lease"] and prev["origin"]==origin,
                    "reuse beyond lease")
        if status=="recorded":
            payload = report["payload"]
            require(d["finding"]["evidence"]==payload and report.get("labels")==d["finding"].get("indices"),
                    "missing evidence")
            if order["kind"]==io.CODE:
                pair = prototypes.collision(order,payload)
                require(d["finding"].get("collision")==pair and not (pair and d["lease"]),
                        "unhandled collision")
                if pair:
                    require(any(w["premise"] in g.nodes and
                                g.nodes[w["premise"]]["kind"]=="lease" and
                                g.nodes[w["premise"]]["value"]==origin
                                for w in g.withdrawals), "collision was not retired")
    else:
        require(action=="fresh" and len(link["parents"])==1, "missing observation")
    if d["lease"]:
        lease = g.nodes[d["lease"]]  # A later turn may have retired it.
        require(payload and lease["kind"]=="lease" and lease["parents"]==[origin]
                and lease["value"]==origin, "invalid lease")
        # Replay the actual join, including the message offered to the model.
        def recorded(node, layer, msg, maximum):
            c, = [c for c in calls if c["node"]==node]
            require(msg==c["message"] and 0<c["maximum"]<=maximum, "different integration input")
            return c["response"]["text"]
        change = ""
        if action=="reuse":
            change = ("\nNew objective for this revision: "+io.compact(q["value"])+
                      "\nPrevious public screen: "+io.compact(prior["screen"])[:550])
        asset = dict(program=program,report=report)
        result = None
        table = d["finding"].get("table")
        if table:
            from cpe.studio import exhibit
            data = g.get(table)
            if table!=origin:
                require(table in link["parents"] and data["kind"]=="exhibit" and
                        data["parents"][0]==origin,"detached table")
                measure = g.get(data["parents"][1])
                plan = partial.instrument(program)
                require(plan and measure["value"]==data["value"] and
                        g.get(measure["parents"][0])["value"]==plan["source"],"changed prefix")
                if action=="new":
                    require(data["parents"][1]==extra,"different table")
                else:
                    require(table==prior["development"]["finding"]["table"],"wrong retained support")
            result = exhibit.write(order,asset,data["value"],recorded,change)
        if result:
            raw, refs, msg, idea = result
            claim = g.get(link["parents"][-1])
            require(claim["kind"]=="interpretation" and claim["parents"]==[link["parents"][0],table]
                    and claim["value"]==idea==d["finding"]["interpretation"], "changed interpretation")
        else:
            raw, refs, msg = discovery.integrate(order,asset,recorded,change,hide_values=hide_values)
        require(refs==d["refs"], "different dependencies")
    else:
        c, = [c for c in calls if c["node"]=="rebuild"]
        raw, msg = c["response"]["text"], c["message"]
        require(not d["refs"], "phantom join")
        if "collision" in d["finding"]:
            i,j = d["finding"]["collision"]
            require(f"between examples {i} and {j}." in msg["text"],"lost design feedback")
    require(content(raw,order)==item["text"], "different assembled product")
    return msg, dict(action=action,observation=status,origin=origin,links=d["refs"],
                     projection=projection,indices=d["finding"].get("indices"),
                     collision=d["finding"].get("collision"),
                     assembled=bool(d["lease"]),integrated=bool(d["refs"]))


def inspect(z, key, status, grades, seen, *, hide_values=False, mode=None, compose_parts=None):
    job = key+"/runs/job/"
    order = decode(z.read(key+"/input.json"))
    ticket = decode(z.read(key+".json"))
    data = decode(z.read(job+"g3.json"))["material"]
    ops = [r["action"] for r in decode(z.read(job+"g2.json"))["operations"]]
    events = list(map(decode,z.read(job+"events.jsonl").splitlines()))
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    tools = [e["details"] for e in events if e["event"]=="Tool"]
    times = ticket.get("trial_ns", [])
    row = dict(first=status["first"], final=status["current"], delivered=status["delivered"],
               terminal=status["terminal"], full_cost=status["resources"],trials=[])
    for grade in grades.values():
        require(seen.setdefault((key,grade["product"]),grade)==grade, "different grades")
    if not data:
        require(not status["delivered"] and status["status"]=="Blocked","missing material")
        row["unsealed_steps"] = len(times)
        return row
    require(candidates(data,mode).keys()==grades.keys(), "coverage")
    g = Lineage(**data["trial_graph"])
    g.check()
    book = data["attempts"]
    check_offsets(times,book,calls,tools,ticket["production_ns"],restore=mode=="recover")
    commissions = (sum(h["operation"]=="develop" for h in data["workspace"]["history"])
                   if compose_parts else len(book)-1)
    require(ops.count("commission")==commissions and ops.count("assemble")==len(book)-1
            and ops.count("project")==sum(t["device"]=="scratch-search/1" for t in tools)
            and ops.count("measure")==sum(t["device"]=="prototype/1" for t in tools), "routing")
    root, = g.get(book[0]["candidate"])["parents"]
    require(g.get(root)["value"]==version(order), "order mismatch")
    a,b,success = 0,0,False
    for i,(item,end) in enumerate(zip(book,times),1):
        m,n = item["calls"],item["tools"]
        stage = [c for c in calls[a:m] if c["state"]=="ok"]
        candidate = g.get(item["candidate"])
        if i==1:
            draft, = [c for c in stage if c["node"]=="draft"]
            msg,changes = draft["message"], {}
            require(content(draft["response"]["text"],order)==item["text"],"initial draft")
        else:
            if compose_parts:
                msg,changes = compose_parts(order,g,root,book[i-2],item,stage,tools[b:n])
            else:
                msg,changes = assembly(order,g,root,book[i-2],item,stage,tools[b:n],hide_values=hide_values)
            require(candidate["parents"]==[item["development"]["assembly"]], "different join")
        require(candidate["kind"]=="candidate" and candidate["value"]==dict(
            number=i,prompt=version(msg),text=version(item["text"])), "different draft")
        ref = g.get(item["decision"])
        screen = g.get(ref["parents"][0])
        require(ref["kind"]=="retain" and ref["value"]==dict(selected=item["selected"],reason=item["reason"])
                and screen["parents"]==[item["candidate"]] and screen["value"]==item["screen"]
                and ref["parents"][1:]==([book[i-2]["decision"]] if i>1 else []), "unbound choice")
        passed = grades["trial"+str(i)]["passed"]
        success |= passed
        ins, outs = (sum(c["response"][field] if c["state"]=="ok" else c.get(fallback,0)
                         for c in calls[:m]) for field,fallback in (("input","count"),("output","maximum")))
        row["trials"].append(dict(candidate_pass=passed,any_pass=success,selected=item["selected"],
            selected_pass=grades["trial"+str(item["selected"])]["passed"],reason=item["reason"],
            repeated=item["repeat"],public=item["screen"]["verdict"],calls=m,tools=n,input=ins,
            output=outs,tokens=ins+outs,decision_ns=end,triggers=[c["node"] for c in stage],**changes))
        a,b = m,n
    require(row["trials"][-1]["selected_pass"]==status["current"] and
            row["trials"][0]["candidate_pass"]==status["first"],"wrong product")
    row["withdrawals"] = len(g.withdrawals)
    return row


def study(era, keys):
    root = Path("records",era)
    require(era=="e81","use the producing tag for this cohort")
    subjects = summarize(root)["orders"]
    seen, arms, pairs = {}, {}, {}
    control_name = "resample"
    for mode in (control_name,"discover"):
        tasks = {}
        for key in keys:
            path = root
            status = subjects[key][mode]
            results = decode((path/"results.json").read_bytes())
            grades = results["arms"][mode][key]["grades"]
            exam, = [value for name,value in results["criteria"].items() if name.startswith(key+".exam.")]
            with ZipFile(path/(mode+".zip")) as z:
                first = next((e["details"] for e in map(decode,z.read(
                    key+"/runs/job/events.jsonl").splitlines()) if e["event"]=="Inference"),{})
                sig = dict(order=version(decode(z.read(key+"/input.json"))),exam=exam,
                           request=version([first.get(s) for s in ("message","seed","maximum")]),
                           response=version(first.get("response")),observed=first.get("state")=="ok")
                row = (inspect(z,key,status,grades,seen) if mode=="discover" else
                       measure(z,key,mode,status,grades,seen))
            tasks[key] = dict(row,signature=sig,cohort=path.name)
        rows = list(tasks.values())
        arms[mode] = dict(tasks=tasks,
                          by_round=[curve(rows,"round",k) for k in (1,2,3)],
                          by_tokens=[curve(rows,"tokens",k) for k in (1000,2500,5000,10000,36000)],
                          by_time=[curve(rows,"decision_ns",k*10**9) for k in (30,60,120,240,1200)],
                          delivered=sum(r["delivered"] for r in rows))
    for key in keys:
        control, new = arms[control_name]["tasks"][key], arms["discover"]["tasks"][key]
        sigs = [a["tasks"][key]["signature"] for a in arms.values()]
        require(len({(s["order"],s["exam"]) for s in sigs})==1, "incomparable orders")
        pairs[key] = dict(matched=sigs[0]["observed"] and all(s==sigs[0] for s in sigs),
                          gain=new["delivered"] and not control["delivered"],
                          loss=control["delivered"] and not new["delivered"],
                          retained_links=next((s.get("links",[]) for i,s in enumerate(new["trials"],1)
                                               if i==new["trials"][-1]["selected"]),[]))
    # A mechanical screen only. Actual use, safety, and the final decision require review.
    review = [k for k,p in pairs.items() if p["matched"] and p["gain"] and p["retained_links"]]
    return dict(arms=arms,pairs=pairs,linked_gains_for_review=review,
                losses=[k for k,p in pairs.items() if p["loss"]])


def previous_prefix():
    # Actual inputs, responses and public measurements up to the first failed tool.
    def prefix(era,key):
        with ZipFile(Path("records",era,"discover.zip")) as z:
            rows = list(map(decode,z.read(key+"/runs/job/events.jsonl").splitlines()))
            order = version(decode(z.read(key+"/input.json")))
        exam = decode(Path("records",era,"results.json").read_bytes())["criteria"][key+".exam.md"]
        calls = []
        for event in rows:
            d = event["details"]
            if event["event"]=="Inference":
                calls.append(version({k:d.get(k) for k in ("message","maximum","response","seed","node")}))
            if event["event"]=="Tool" and d["device"]=="prototype/1":
                return dict(order=order,exam=exam,calls=calls,observation=version(d["result"]),
                            status=d["result"]["status"])
        return None
    a,b = prefix("e80","argument"),prefix("e81","repeat")
    return dict(earlier=a,now=b,matched=bool(a and a==b and len(a["calls"])==3 and a["status"]=="unavailable"))


if __name__=="__main__":
    era, = sys.argv[1:]
    require(set(summarize(Path("records",era))["orders"])=={"argument","code","repeat"},"cohort changed")
    sys.stdout.buffer.write(encode(dict(unseen=study(era,["argument","code"]),
                                       development=study(era,["repeat"]),
                                       prefix=previous_prefix())))
