"""Bounded, post-seal predicate audit against the separately authored feasible sets."""
from pathlib import Path
import sys
from math import prod

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import finite, ground, lab_worker
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from study_outcome import receipts


def audit(order,data,calls,allowed):
    fields = order["fields"]
    graph = Lineage(**data["trial_graph"])
    graph.check()
    tools = iter(c for c in calls if c["device"]==finite.DEVICE.identity)
    profiles = iter(c for c in calls if c["device"]==finite.FRONTIER.identity)
    bench = iter(c for c in calls if c["device"]=="workbench/1")
    inputs = {}
    coverage = []
    tested = {}
    originals = {}
    approved = set()
    for node in ordered(graph):
        v,kind = node["value"],node["kind"]
        if kind=="candidate":
            for parent in node["parents"]:
                proposal = graph.get(parent)
                if proposal["kind"]=="sweep":
                    pred = graph.get(proposal["value"]["predicate"])["value"]
                    if "adapter_of" in pred:
                        require(parent in approved,"missing earlier original recheck")
        if kind=="measurement":
            op = next(bench)
            require(version(v["result"])==version(op["result"]),"unbound observation")
            inputs[version(node)] = op["inputs"]
        if kind=="domains":
            require(v["order"]==version(order) and fields==v["fields"],"axis order")
        if kind=="predicate":
            require(v["request"]==version(order),"changed order")
            if "units" in v:
                from cpe.studio.factors import join
                units = [graph.get(r)["value"] for r in v["units"]]
                require(all(r in node["parents"] for r in v["units"]) and
                        len({u["partition"] for u in units})==1 and
                        v["source"]==join({u["index"]:u["source"] for u in units}),
                        "changed relation")
            if "adapter_of" in v:
                old = graph.get(v["adapter_of"])["value"]
                failed = graph.get(v["failed"])["value"]
                require(old["domain"]==v["domain"] and failed["predicate"]==v["adapter_of"]
                        and not failed["result"]["ok"] and failed["result"]["error"]=="ValueError"
                        and v["source"]==finite.adapt(old["source"]),"adapter binding")
            for ref in node["parents"]:
                parent = graph.get(ref)
                if parent["kind"]=="reuse-model":
                    require(v["source"].startswith(ground.HEADER+"    observed = simulate(xs)\n")
                            and v["source"].endswith("\n\n"+parent["value"]["source"]),
                            "model detached")
        if kind=="reuse-model":
            origin = graph.get(v["origin"])
            if origin["kind"]=="contrast":
                old = graph.get(origin["value"]["program"])["value"]
                model = "def simulate(xs):\n"+old["source"].removeprefix(ground.HEADER)
                require(graph.get(v["observation"])["value"]["xs"]!=old["input"],"same trial")
            else:
                require(origin["kind"]=="simulation" and
                        origin["value"]["order"]==version(order),"unknown origin")
                model = origin["value"]["source"]
            obs = graph.get(v["observation"])["value"]
            require(v["source"]==model and obs["result"]["ok"] and obs["entry"]=="simulate"
                    and inputs[v["observation"]]==version([{"model.py":model},"simulate",obs["xs"]])
                    and obs["files"]=={"model.py":version(model)},"invalid model")
        if kind in ("prefix","contrast"):
            report = v if kind=="prefix" else graph.get(v["profile"])["value"]
            sweep = graph.get(report["sweep"])["value"]
            p = graph.get(sweep["predicate"])["value"]
            grid = graph.get(p["domain"])["value"]["axes"]
            require(sweep["result"]["ok"] and not sweep["result"]["value"]["matched"],
                    "profile without failed conjunction")
            if kind=="prefix":
                op = next(profiles)
                require(op["inputs"]==version([p["source"],grid]) and
                        version(op["result"])==version(report["result"]),"wrong profile")
                if report["result"]["ok"]:
                    detail = report["result"]["value"]
                    live = detail["remaining"]
                    require(detail["visited"]==prod(map(len,grid)) and live[-1]==0 and
                            live==sorted(live,reverse=True) and all(
                            x in axis for x,axis in zip(detail["sample"],grid,strict=True)),
                            "invalid prefix")
            else:
                xs = report["result"]["value"]["sample"]
                program = graph.get(v["program"])["value"]
                require(program["request"]==version(order) and program["input"]==xs,"input")
                for field,code in (("prior",p["source"]),("replay",program["source"])):
                    measurement = graph.get(v[field])["value"]
                    require(measurement["files"]=={"probe.py":version(code)} and
                            inputs[v[field]]==version([{"probe.py":code},"probe",xs]) and
                            measurement["entry"]=="probe" and measurement["xs"]==xs,"replay")
        if kind not in ("point","sweep"):
            continue
        predicate = graph.get(v["predicate"])["value"]
        axes = graph.get(predicate["domain"])["value"]["axes"]
        source = predicate["source"]
        require(lab_worker.bounded(axes),"invalid search")
        if kind=="point":
            obs = graph.get(v["observation"])["value"]
            require(obs["entry"]=="probe" and obs["files"]=={"probe.py":version(source)}
                    and inputs[v["observation"]]==version([{"probe.py":source},"probe",obs["xs"]])
                    and obs["xs"]==[v["row"][k] for k in fields] and
                    ground.checks(obs["result"])==v["tests"],"experiment linkage")
            if v["role"]=="current":
                require(decode(data["first"].encode())==v["row"],"stale current")
            elif v["role"]=="original":
                row,ref = originals[v["predicate"]]
                require(row==v["row"],"wrong original recheck")
                if v["tests"] and all(v["tests"].values()):
                    approved.add(ref)
            else:
                require(tested[v["predicate"]]==v["row"] and v["tests"]
                        and all(v["tests"].values()),"retest")
            continue
        tool = next(tools)
        require(predicate["domain"]==v["domain"] and tool["inputs"]==version([source,axes])
                and version(v["result"])==version(tool["result"]),"wrong sweep")
        context = {}
        if "units" in predicate:
            group = [graph.get(r)["value"] for r in predicate["units"]]
            total = len(graph.get(group[0]["partition"])["value"]["groups"])
            context.update(complete=len(group)==total,groups=[u["index"] for u in group])
        if not v["result"]["ok"]:
            coverage.append(dict(status="unavailable",**context))
            continue
        value = v["result"]["value"]
        require(value["visited"]==prod(map(len,axes)),"incomplete enumeration")
        selected = value["first"]
        if selected is not None:
            tested[v["predicate"]] = dict(zip(fields,selected,strict=True))
            if "adapter_of" in predicate:
                originals[predicate["adapter_of"]] = (tested[v["predicate"]],version(node))
        hits = inside = failed = 0
        for row in allowed:
            xs = [row[k] for k in fields]
            if all(x in axis for x,axis in zip(xs,axes,strict=True)):
                inside += 1
                result = ground.checks(lab_worker.run({"probe.py":source},"probe",xs,trace=False))
                if result is None:
                    failed += 1
                elif all(result.values()):
                    hits += 1
        coverage.append(dict(status="available",visits=value["visited"],matched=value["matched"],
                 missing_domain=len(allowed)-inside,unconfirmed=failed,
                 rejected=inside-hits-failed,correct=hits,
                 excess=None if failed else value["matched"]-hits,
                 first_valid=tested.get(v["predicate"]) in allowed if selected else None,**context))
        if context.get("complete") is False:
            # A necessary condition may intentionally retain non-solutions.
            partial = coverage[-1]
            partial["retained_valid"] = partial.pop("correct")
            partial["retained_other"] = partial.pop("excess")
            del partial["first_valid"]
    require(next(tools,None) is None,"unattributed tool")
    require(next(profiles,None) is None,"unattributed profile")
    require(next(bench,None) is None,"unattributed measurement")
    for draft in data["attempts"]:
        if draft["plan"]["route"]=="enumerated":
            origin = graph.get(graph.get(draft["candidate"])["parents"][-1])
            require(origin["kind"]=="sweep" and
                    decode(draft["text"].encode())==tested[origin["value"]["predicate"]],"projection")
    return coverage


def study(exam,era="e144",mode="constructive"):
    from zipfile import ZipFile
    p = Path("records")/era
    report = {}
    for name,pin in decode(read(Path("examples")/era/"criteria.json")).items():
        raw = read(exam/name)
        require(digest(raw)==pin,"changed exam")
        key = name.split(".")[0]
        order,data,_ = receipts(p,mode,key)
        with ZipFile(p/(mode+".zip")) as z:
            events = map(decode,z.read(key+"/runs/job/events.jsonl").splitlines())
            tools = [e["details"] for e in events if e["event"]=="Tool"]
        report[key] = audit(order,data,tools,decode(raw))
    return report


if __name__=="__main__":
    root = Path(sys.argv[1])
    results = study(root) if len(sys.argv)==2 else {
        mode:study(root,sys.argv[2],mode) for mode in (
            ("factor","sharedcase") if sys.argv[2]=="e157" else
            ("constructive","factor") if sys.argv[2]=="e152" else
            ("constructive","shortcircuit") if sys.argv[2]=="e151" else
            ("progressive","reconstruct") if sys.argv[2] in ("e149","e150") else
            ("constructive","compactcase" if sys.argv[2]=="e145" else "progressive"))}
    sys.stdout.buffer.write(encode(results))
