"""Independent per-version examination of published studio records after matching-tag replay."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_e77 import check_offsets,curve
from study_freedom import summarize


def audit_stages(order,graph,last,row,paid,tools,final):
    """Rebuild the staged requests and joins from receipts, without running candidates."""
    from cpe.generative.worker import exact
    from cpe.studio import footholds, library
    entries = {a["name"]:a for a in order["api"]}
    made = row["made"]
    pending = [k for k in entries if graph.get(last["checks"][k])["value"]["verdict"]!="Pass"]
    require(made==(pending or list(entries)) and set(row["stages"])==set(made)
            and row["premise"] is None and len(tools)==2*len(made),"stage scope")
    events = iter(sorted(paid+tools,key=lambda e:e["call"]))

    def reply(action,request):
        event = next(events,None)
        require(event and event.get("node")==action and event["message"]==request,
                "unbound stage request")
        return content(event["response"]["text"],order)

    def exercise(device,args,result):
        event = next(events,None)
        require(event and event.get("device")==device and event["inputs"]==version(args)
                and version(event["result"])==version(result),"unbound stage test")

    results = {}
    for name in made:
        entry = entries[name]
        previous = last["checks"][name]
        prior = graph.get(previous)["value"]
        ref = row["stages"][name]
        route = graph.get(ref)
        require(route["kind"]=="route" and len(route["parents"])==1,"stage route")
        observation = graph.get(route["parents"][0])
        require(observation["kind"]=="measurement" and len(observation["parents"])==1,"stage test")
        proto = graph.get(observation["parents"][0])
        request = footholds.reduce(order,entry,prior)
        program = reply("prototype",request)
        root = graph.get(last["parts"][name])["parents"][0]
        require(graph.get(root)["kind"]=="order" and graph.get(root)["value"]==version(order)
                and proto["kind"]=="prototype" and proto["parents"]==[root,previous]
                and proto["value"]==dict(program=program,request=version(request)),"stage source")
        report = observation["value"]
        contract = footholds.contract(entry)
        exercise("prototype/1",[contract,program],report)
        require(report["contract"]==version(contract) and report["artifact"]==version(program)
                and report["status"] in ("recorded","unavailable"),"stage measurement")
        matches = None
        if report["status"]=="recorded":
            values = report["payload"]["observed"]
            require(len(values)==len(entry["tests"]),"stage sample count")
            matches = [exact(x,t["expected"]) for x,t in zip(values,entry["tests"],strict=True)]
            require(report["runs"]==2 and version(matches)==version(report["payload"]["matches"]),
                    "stage comparison")
        direct = library.request(order,[entry],None,dict(result=prior))
        reason = footholds.obstacle(entry,program,report)
        if reason:
            choice,request = "flat",direct
            code = reply("implement",request)
        else:
            request = footholds.extend(order,entry,program,report)
            finish = reply("implement",request)
            code,reason = footholds.combine(entry,program,finish)
            choice = "compose"
            if reason:
                choice,request = "direct",direct
                code = reply("fallback",request)
        part = graph.get(row["parts"][name])
        require(route["value"]==dict(choice=choice,reason=reason)
                and part["parents"]==[root,ref]
                and part["value"]==dict(name=name,text=code,request=version(request)),
                "stage implementation")
        check = graph.get(row["checks"][name])["value"]
        exercise("component/1",[[entry],code],check)
        results[name] = dict(prior=prior["verdict"],status=report["status"],runs=report["runs"],
                             matches=matches,choice=choice,reason=reason,
                             kept=final["parts"][name]==row["parts"][name])
    require(next(events,None) is None,"unaccounted stage action")
    return results


def examine(z,mode,key,status,grades):
    job = key+"/runs/job/"
    order = decode(z.read(key+"/input.json"))
    obj = decode(z.read(job+"g3.json"))["material"]
    ticket = decode(z.read(key+".json"))
    out = dict(delivered=status["delivered"],resource=status["resources"],terminal=status["terminal"],
               trials=[],initial=None)
    if not obj:
        require(not status["delivered"],"release without ledger")
        return out
    events = list(map(decode,z.read(job+"events.jsonl").splitlines()))
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    tools = [e["details"] for e in events if e["event"]=="Tool"]
    steps = decode(z.read(job+"g2.json"))["operations"]
    book = obj["attempts"]
    ticks = ticket["trial_ns"]
    check_offsets(ticks,book,calls,tools,ticket["production_ns"])
    graph = Lineage(**obj["trial_graph"])
    graph.check()
    frozen = Lineage(graph.nodes)
    names = [a["name"] for a in order["api"]] if mode!="module" else ["module"]
    last,passed,c,t = None,False,0,0
    withdrawn = {r for w in graph.withdrawals for r in w["affected"]}
    scope = sum(len(r["made"])-1 for r in book if "revision" in r)
    require(len(graph.withdrawals)==scope+sum(s["action"]=="withdraw" for s in steps),"withdrawal count")
    for i,(row,tick) in enumerate(zip(book,ticks,strict=True),1):
        m,n = row["calls"],row["tools"]
        paid = [x for x in calls[c:m] if x["state"]=="ok"]
        made = row["made"]
        built = [x for x in paid if x["node"]=="implement"]
        require(("stages" in row)==(mode=="foothold" and i==2),"unexpected or missing stages")
        stages = {}
        if "stages" in row:
            stages = audit_stages(order,frozen,last,row,paid,tools[t:n-1],book[-1])
        referrals = {}
        if "relations" in row:
            from cpe.studio import relations
            allowed = (mode in ("relink","roomier") and i in (2,4)) or (mode=="foothold" and i==4)
            require(allowed and last and last["decision"] in withdrawn,
                    "missing withdrawal")
            verdicts = {k:frozen.get(last["checks"][k])["value"] for k in names}
            failing = [k for k in names if verdicts[k]["verdict"]=="Fail"]
            passed_names = {k for k in names if verdicts[k]["verdict"]=="Pass"}
            require(set(failing)==set(row["relations"]) and not passed_names.intersection(made),
                    "unjustified reconstruction")
            diagnostic_calls = iter(c for c in paid if c["node"]=="diagnose")
            def replay(action,role,msg,cap):
                event = next(diagnostic_calls,None)
                require(event and event["message"]==msg and event["maximum"]<=cap,"diagnosis source")
                return event["response"]["text"]
            for k in failing:
                old = last["parts"][k]
                trace = row["relations"][k]
                note = frozen.get(trace)
                marker = note["parents"][0]
                sample = frozen.get(marker)
                error = verdicts[k]["errors"][:1]
                entry = {a["name"]:a for a in order["api"]}[k]
                shape = {type(v) for t in entry["tests"] for v in t["args"][0]}
                choices = [a for a in order["api"] if a["name"] in passed_names and shape
                           and {type(v) for t in a["tests"] for v in t["args"][0]}==shape]
                decision = relations.interpret(order,entry,error,choices,replay)
                reference = decision and decision["reference"]
                ctx = dict(contradiction=error,proposal=decision)
                if reference and reference!="-":
                    part = last["parts"][reference]
                    require(part==row["parts"][reference] and part not in withdrawn,"lost reference")
                    ctx["example"] = dict(public_only=reference,source=graph.get(part)["value"]["text"])
                require(old in withdrawn and last["checks"][k] in withdrawn and
                        sample["value"]==dict(name=k,version=old,error=error)
                        and note["parents"]==[marker]+[last["checks"][a["name"]] for a in choices]
                        and note["value"]==ctx and trace in frozen.get(row["parts"][k])["parents"],
                        "broken reference chain")
                from cpe.studio.library import request
                require(built[made.index(k)]["message"]==request(order,[entry],ctx,None),"unbound repair")
                referrals[k] = dict(eligible=[a["name"] for a in choices],reference=reference)
            require(next(diagnostic_calls,None) is None,"untraced extra diagnosis")
        revision = row.get("revision")
        projected = {}
        if revision:
            from cpe.studio import redesign
            require(mode=="reframe" and i==2 and last and last["decision"] in withdrawn,"unbound revision")
            design = graph.get(revision["design"])
            proto = graph.get(revision["prototype"])
            obs = graph.get(revision["sample"])
            old = obs["value"]["rejected"]
            failures = {k:last["parts"][k] for k in names
                        if frozen.get(last["checks"][k])["value"]["verdict"]=="Fail"}
            require(old==failures and list(failures)==made and
                    all(r in withdrawn and last["checks"][k] in withdrawn for k,r in old.items()) and
                    not any(r in withdrawn for r in row["parts"].values()),"wrong revision scope")
            feedback = {k:frozen.get(last["checks"][k])["value"]["errors"][:1] for k in made}
            analysis,proposal = paid[:2]
            note = content(analysis["response"]["text"],order)
            program = content(proposal["response"]["text"],order)
            require(design["parents"]==[revision["sample"]] and proto["parents"]==[revision["design"]]
                    and obs["value"]["feedback"]==feedback and analysis["node"]=="compare"
                    and analysis["message"]==redesign.compare(order,made,feedback)
                    and design["value"]==dict(affected=made,note=note)
                    and proposal["node"]=="prototype" and proposal["message"]==redesign.implement(order,made,note)
                    and proto["value"]==dict(request=version(proposal["message"]),program=program),"bad proposal")
            projected = redesign.project(program,made)
            require(bool(projected)==revision["compiled"],"compiled status")
        require(len(built)+len(projected)==len(made) and set(row["parts"])==set(names),"scope")
        if i==1:
            out["initial"] = version([{k:a[k] for k in ("node","device","message","maximum","seed","response")}
                                      for a in paid])
        ref = row["premise"]
        hyp = frozen.get(ref)["value"] if ref else None
        affected = hyp["applies"] if hyp else []
        wrong = []
        if hyp and "predict" in hyp:
            for a in order["api"]:
                if a["name"] in affected and version(a["tests"][0]["expected"])!=version(hyp["predict"][a["name"]]):
                    wrong.append(a["name"])
        require(wrong==row["dispute"],"unsupported contradiction")
        retained,results,lines = [],{},[]
        for name in names:
            part = row["parts"][name]
            node = frozen.get(part)
            source = node["value"]["text"]
            lines.append(source)
            require(node["value"]["name"]==name and node["kind"]=="part" and
                    ((ref in node["parents"])==(name in affected)),"exposure")
            if projected and name in made:
                require(revision["prototype"] in node["parents"] and node["value"]["request"]==
                        version(proposal["message"]) and source==content(projected[name],order),"projection drift")
            elif name not in made:
                require(last and part==last["parts"][name] and row["checks"][name]==last["checks"][name],
                        "part drift")
                retained.append(name)
            elif name not in stages:
                call = built[made.index(name)]
                require(version(call["message"])==node["value"]["request"] and
                        content(call["response"]["text"],order)==source,"changed implementation")
            checked = frozen.get(row["checks"][name])
            if mode!="module":
                require(checked["parents"]==[part] and checked["kind"]=="unit_test","wrong component check")
            results[name] = checked["value"]["verdict"]
        if row["reopened"]:
            obs = graph.get(row["reopened"])["value"]
            require(last and last["premise"]==obs["disputed"] and last["dispute"]==obs["failed"]
                    and set(obs["affected"])<=set(made) and last["decision"] in withdrawn
                    and all(last["parts"][k] in withdrawn for k in obs["affected"])
                    and all(p not in withdrawn for p in row["parts"].values()),"stale reassembly")
        combined = content("\n".join(lines),order)
        grade = grades["trial"+str(i)]
        require(combined==row["text"] and digest(combined.encode())==grade["product"]
                and frozen.get(row["candidate"])["parents"]==[row["parts"][k] for k in names]
                and tools[n-1]["result"]==row["screen"],"changed integrated product")
        passed |= grade["passed"]
        ins,outs = (sum(a["response"][field] if a["state"]=="ok" else a.get(fallback,0)
                         for a in calls[:m]) for field,fallback in (("input","count"),("output","maximum")))
        out["trials"].append(dict(calls=m,tools=n,input=ins,output=outs,tokens=ins+outs,
            decision_ns=tick,formation=[p["node"] for p in paid],produced=made,reused=retained,
            projected_to=affected,forecast_mismatch=wrong,component=results,
            reopened=bool(row["reopened"]),public=row["screen"]["verdict"],any_pass=passed,
            selected_pass=grade["passed"],later_invalidated=row["decision"] in withdrawn))
        if revision:
            out["trials"][-1]["projected_program"] = list(projected)
        if referrals:
            out["trials"][-1]["referrals"] = referrals
        if stages:
            out["trials"][-1]["stages"] = stages
        last,c,t = row,m,n
    graph.get(last["decision"])
    require(last["text"]==obj["current"] and last["selected"]==len(book),"stale choice")
    return out


def study(path):
    data = summarize(path)
    results = decode(read(path/"results.json"))
    rows = {}
    for mode,arm in results["arms"].items():
        with ZipFile(path/(mode+".zip")) as z:
            tasks = {k:examine(z,mode,k,data["orders"][k][mode],r["grades"]) for k,r in arm.items()}
        samples = list(tasks.values())
        caps = (1000,3000,5000,10000,70000)
        if mode in ("roomier","foothold"):
            caps += (100000,)
        rows[mode] = dict(tasks=tasks,curve=[curve(samples,"round",n) for n in range(1,6)],
                          by_tokens=[curve(samples,"tokens",n) for n in caps],
                          by_time=[curve(samples,"decision_ns",n*10**9) for n in (30,60,120,240,480,2100)])
    pairs = {}
    for key in data["orders"]:
        arm = next(k for k in ("foothold","relink","reframe","retire") if k in rows)
        control = "roomier" if arm=="foothold" else "common"
        if control=="roomier":
            limits = data["orders"][key]
            require(limits[control]["limits"]==limits[arm]["limits"],"unequal production budgets")
        a,b = (rows[mode]["tasks"][key] for mode in (control,arm))
        pairs[key] = dict(matched=bool(a["initial"]) and a["initial"]==b["initial"],
                          added=b["delivered"] and not any(rows[m]["tasks"][key]["delivered"]
                                                          for m in rows if m!=arm),
                          loss=a["delivered"] and not b["delivered"])
    return dict(arms=rows,pairs=pairs)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
