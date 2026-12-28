"""Post-seal comparison of constructing a design and applying the selected product."""
from collections import deque
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio import design, ground
from study_workshop import ordered, report
from study_freedom import summarize


def applications(z, key):
    path = key+"/runs/job/"
    data = decode(z.read(path+"g3.json"))["material"]
    if not data:
        return []
    order = decode(z.read(key+"/input.json"))
    events = map(decode,z.read(path+"events.jsonl").splitlines())
    tools = [e["details"] for e in events if e["event"]=="Tool"]
    z3 = deque((t["inputs"],version(t["result"])) for t in tools if t["device"]=="z3-qf-lia/2")
    bench = deque((t["inputs"],version(t["result"])) for t in tools if t["device"]=="workbench/1")
    attempts = {}
    graph = Lineage(**data["trial_graph"])
    graph.check()
    drafts = data["attempts"]
    by_ref = {d["candidate"]:d for d in drafts}
    trace = []
    active = None
    pending = None
    formulas = {}
    for node in ordered(graph):
        kind, v = node["kind"],node["value"]
        if kind=="retention":
            active = v["selected"]
        if kind=="measurement":
            require(bench and version(v["result"])==bench[0][1],"chronology")
            attempts[version(node)] = (len(attempts),bench.popleft()[0])
        if kind=="source-case":
            apparatus = graph.get(v["apparatus"])
            source = apparatus["value"]["source"]
            obs = graph.get(v["observation"])["value"]
            row = v["row"]
            xs = [row[k] for k in order["fields"]] if row else []
            require(apparatus["kind"]==("source-test" if row else "compute-design")
                    and apparatus["value"]["request"]==version(order)
                    and obs["entry"]=="probe" and obs["xs"]==xs
                    and obs["files"]=={"probe.py":version(source)}
                    and attempts[v["observation"]][1]==version([{"probe.py":source},"probe",xs]),
                    "source experiment drift")
            result = obs["result"]
            value = ground.checks(result) if row else (design.read_design(order,
                    encode(result.get("value")).decode()) if result["ok"] else None)
            require(value==v["result"],"observation mismatch")
            if v["label"]=="current":
                require(row==decode(drafts[active-1]["text"].encode()),"stale draft")
            trace.append(dict(step=kind,label=v["label"],instrument=version(source),
                              row=row,observed=value,executions=result.get("executions",0)))
        if kind=="resolution":
            require(by_ref[v["base"]]["number"]==active and
                    all(graph.get(p)["kind"]=="source-case" for p in v["samples"]),"source resolution")
            trace.append(dict(step=kind,choice=v["choice"],reason=v["reason"]))
        if kind=="situation":
            d = by_ref[v["base"]]
            latest = drafts[v["proposed"]-1]
            require(v["number"]==v["selected"]==latest["selected"]==d["number"]==active,"not active")
            # G3 puts the preceding node first, not necessarily the first observation.
            refs = sorted((p for p in node["parents"] if p in attempts),key=attempts.get)
            executions = 0
            pairs = v["failed"].get("actual",[])
            for p,sample in zip(refs,pairs,strict=True):
                obs = graph.get(p)["value"]
                require(attempts[p][1]==version([{"product.py":d["text"]},obs["entry"],obs["xs"]]),
                        "workbench input")
                result = obs["result"]
                executions += result["executions"]
                require(obs["files"]=={"product.py":version(d["text"])}
                        and obs["xs"]==v["failed"]["required"]["args"][0]
                        and obs["entry"]==sample["function"] and result["ok"]==sample["measured"]
                        and (not result["ok"] or result["value"]==sample["value"]),"execution drift")
                if "expected" in sample:
                    require(any(a["name"]==obs["entry"] and any(
                        version(t)==version(dict(args=[obs["xs"]],expected=sample["expected"]))
                        for t in a["tests"]) for a in order["api"]),"misattributed contract")
            trace.append(dict(step=kind,selected=v["number"],at=v["proposed"],
                              target=v["failed"].get("target"),operations=len(pairs),executions=executions,
                              measured=sum(int(p["measured"]) for p in pairs)))
        if kind=="paired":
            from cpe.studio import construct
            procedure = graph.get(v["conditions"])["value"]
            basis = graph.get(procedure["base"])["value"]
            sample = basis["failed"]["actual"][0]
            require(procedure["order"]==version(order) and sample["measured"] and
                    procedure["name"]==sample["function"] and basis["number"]==active,
                    "inactive measurement")
            pair = []
            for ref,value in zip(v["observations"],(sample["expected"],sample["value"]),strict=True):
                obs = graph.get(ref)["value"]
                wrapper = construct.paired_check(procedure["source"],value)
                require(obs["xs"]==basis["failed"]["required"]["args"][0] and
                        obs["files"]=={"probe.py":version(wrapper)} and obs["entry"]=="probe" and
                        attempts[ref][1]==version([{"probe.py":wrapper},"probe",obs["xs"]]),
                        "property check")
                pair.append(obs["result"])
            result = dict(ok=all(r["ok"] for r in pair),value=[r.get("value") for r in pair])
            require(v["outcome"]==construct.distinguish(result),"property result")
            trace.append(dict(step=kind,unit=procedure["name"],outcome=v["outcome"],selected=active))
        if kind=="interface-model":
            require(v["order"]==version(order),"changed order")
            trace.append(dict(step=kind,first=(v["plan"] or {}).get("first")))
        if kind=="composition":
            require(by_ref[v["base"]]["number"]==active,"wrong source")
            sources = [graph.get(p)["value"] for p in node["parents"] if graph.get(p)["kind"]=="unit"]
            require(sorted(n["name"] for n in sources)==sorted(v["units"]) and
                    all(n["base"]==v["base"] for n in sources),"composition")
            trace.append(dict(step=kind,units=v["units"],selected=active))
        if kind=="scope":
            require(by_ref[v["base"]]["number"]==active,"inactive base")
            trace.append(dict(step=kind,selected=active,unit=v["unit"],stalled=v["stalled"]))
        if kind=="construction":
            require(graph.get(v["observation"])["kind"]=="situation","missing observation")
            trace.append(dict(step=kind,target=v["unit"],proposed_design=bool(v["plan"])))
        if kind in ("effect","installation"):
            d,old,live = [by_ref[v[k]] for k in ("proposal","base","active")]
            selected = d["selected"]
            if d["plan"]["route"]=="recombine" and selected!=active:
                # The initial donor was rejected; a subsequent partial application
                # from this same donor must account for the installed version.
                require(kind=="effect" and selected==old["number"] and d["added"] and d["lost"]
                        and d["number"]<active<=len(drafts), "unexpected intervening decision")
                for item in drafts[d["number"]:active]:
                    edge = graph.get(graph.get(item["candidate"])["parents"][0])
                    require(item["plan"]["route"]=="partial" and item["base"]==old["number"]
                            and item["selected"]==(active if item["number"]==active else selected)
                            and edge["kind"]=="intervention" and edge["value"]["base"]==v["base"]
                            and edge["value"]["donor"]==v["proposal"], "unrelated intervention")
                require(not live["lost"] and set(live["added"]).intersection(d["added"]),
                        "lost conditions or no recovery")
                selected = active
            require(d["base"]==old["number"] and selected==live["number"]==active
                    and v["changed"]==(live["text"]!=old["text"]),"selection drift")
            row = dict(step=kind,base=d["base"],proposal=d["number"],
                       selected=selected,changed=v["changed"])
            if selected!=d["selected"]:
                row.update(after_proposal=d["selected"])
            if d["plan"]["route"]=="project":
                origin = graph.get(graph.get(d["candidate"])["parents"][-1])
                if origin["kind"]=="binding":
                    origin, = [graph.get(p) for p in origin["parents"]
                               if graph.get(p)["kind"]=="formulation"]
                require(origin["kind"]=="formulation","model not linked")
                witness = origin["value"]["result"]["model"]
                require(decode(d["text"].encode())=={k:witness[k] for k in order["fields"]},
                        "projection drift")
                row.update(direct_projection=True)
            if d["plan"]["route"]=="calculated":
                source = graph.get(d["candidate"])["parents"][-1]
                resolved = [node["value"] for node in graph.nodes.values()
                            if node["kind"]=="source-case" and node["value"]["apparatus"]==source]
                require(len(resolved)==1 and resolved[0]["result"]==decode(d["text"].encode()),
                        "calculation drift")
                row.update(direct_calculation=True)
            if kind=="effect":
                gain = set(live["trace"]["passed"])-set(old["trace"]["passed"])
                require(sorted(gain)==v["gain"],"public observations changed")
                row.update(gained=v["gain"],proposal_lost=d["lost"])
            trace.append(row)
        if kind in ("formulation","application","binding","undecided","difference","revisit"):
            result = v["result"]
            status = result["status"]
            if status not in ("direct","unmapped"):
                args = [v["source"]]
                if pending is not None:
                    require(pending==v["source"],"solver input changed")
                    args.append("simple")
                    pending = None
                require(z3 and z3.popleft()==(version(args),version(result)),"Z3 operation")
            row = dict(step=kind,status=status,executions=result.get("executions",0))
            if kind=="undecided":
                require(status=="unknown","unnecessary fallback")
                pending = v["source"]
            elif kind=="difference":
                require(all(key in formulas for key in v["models"].values()),"missing comparison")
                probe = v["row"]
                if status=="sat":
                    require(probe["example"]=={k:result["model"][k] for k in order["fields"]}
                            and probe["violated"],"missing concrete difference")
                row.update(allows=probe["allows"],violations=len(probe.get("violated",[])))
            elif kind=="revisit":
                require(v["model"] in formulas and v["source"]==design.bind(formulas[v["model"]],v["example"]),
                        "different replay")
                row.update(expected=v["expected"],origin=v["origin"])
            elif kind=="formulation":
                formulas[version(v["source"])] = v["source"]
                row.update(formula=version(v["source"]))
                require(v["request"]==version(order),"changed request")
                row.update(variables=len(result.get("model",{})),unique=result.get("unique"))
            else:
                d = by_ref[v["candidate"]]
                require(v["digest"]==version(d["text"]) and d["number"]==d["selected"]==v["number"]==active,
                        "unselected document")
                if kind=="binding":
                    require(decode(d["text"].encode())==v["fields"]
                            and set(v["fields"])==set(order["fields"]),"incomplete mapping")
                    row.update(selected=d["number"],actual_bindings=len(v["fields"]))
                else:
                    row.update(selected=d["number"],inferred_bindings=len(v["assumed_mapping"]))
            trace.append(row)
        if kind=="reconsideration":
            require(v["order"]==version(order) and by_ref[v["incumbent"]]["number"]==active,"wrong context")
            trace.append(dict(step=kind,choice=(v["decision"] or {}).get("choice")))
        if kind=="model-choice-design":
            require(not v["source"] or v["source"] in formulas,"missing model")
            trace.append(dict(step=kind,**v))
        if kind=="interpretation":
            require(v["order"]==version(order),"changed order")
            trace.append(dict(step=kind,route=(v["notes"] or {}).get("route")))
        if kind in ("design","use"):
            decision = v.get("decision") or v.get("judgement") or {}
            trace.append(dict(step=kind,action=decision.get("action")))
    require(not z3 and not bench and pending is None,"missing observations")
    return trace


def study(era):
    require(era in ("e133","e134","e135","e136","e137","e138","e139","e140","e141","e142","e143","e144","e145","e146","e147","e148","e149","e150","e151","e152","e153","e154","e155","e156","e157","e158","e159","e160","e161","e162","e163","e164","e165","e166","e167","e168","e169","e170","e171","e172","e173","e174","e175"),"cohort")
    root = Path("records")/era
    rows = report(era)
    require(encode(rows)==read(root/"workshop.json"),"workshop drift")
    out = {}
    for key,order in rows["orders"].items():
        pair = {}
        for name,arm in order["arms"].items():
            with ZipFile(root/(name+".zip")) as z:
                trace = applications(z,key)
            pair[name] = dict(first=arm["initial"],passed=arm["qualified"],
                              selected=arm.get("selected"),delivered=arm["shipped"],
                              stop=arm["stop"],trace=trace)
        out[key] = dict(matched=order["same_first"],arms=pair)
    summary = summarize(root)
    require(summary==decode(read(root/"comparison.json")),"resource drift")
    costs = summary["orders"]
    fields = ("calls","tools","input_tokens","output_tokens","intervention","wall_ns","inference_ns")
    resources = {mode:{k:sum(c[mode]["resources"][k] for c in costs.values()) for k in fields}
                 for mode in next(iter(costs.values()))}
    return dict(orders=out,resources=resources)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1])))
