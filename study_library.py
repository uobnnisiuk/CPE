"""Independent per-version examination of published studio records after matching-tag replay."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_e77 import check_offsets,curve
from study_freedom import summarize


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
        referrals = {}
        if "relations" in row:
            from cpe.studio import relations
            require(mode=="relink" and i in (2,4) and last and last["decision"] in withdrawn,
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
            elif name in made:
                call = built[made.index(name)]
                require(version(call["message"])==node["value"]["request"] and
                        content(call["response"]["text"],order)==source,"changed implementation")
            else:
                require(last and part==last["parts"][name] and row["checks"][name]==last["checks"][name],
                        "part drift")
                retained.append(name)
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
        rows[mode] = dict(tasks=tasks,curve=[curve(samples,"round",n) for n in range(1,6)],
                          by_tokens=[curve(samples,"tokens",n) for n in (1000,3000,5000,10000,70000)],
                          by_time=[curve(samples,"decision_ns",n*10**9) for n in (30,60,120,240,480,2100)])
    pairs = {}
    for key in data["orders"]:
        arm = next(k for k in ("relink","reframe","retire") if k in rows)
        a,b = (rows[mode]["tasks"][key] for mode in ("common",arm))
        pairs[key] = dict(matched=bool(a["initial"]) and a["initial"]==b["initial"],
                          added=b["delivered"] and not any(rows[m]["tasks"][key]["delivered"]
                                                          for m in rows if m!=arm),
                          loss=a["delivered"] and not b["delivered"])
    return dict(arms=rows,pairs=pairs)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
