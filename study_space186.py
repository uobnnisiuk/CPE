"""Post-seal ablation. Only public proposals or axes enter the isolated worker."""
from itertools import product
from math import prod
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import candidates, design, finite, forward, ground, lab_worker, workshop
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import Lineage, ordered

ROOT = Path("records/e186")
BOUND = 4096


def flags(files, compact, points, *, conjunction=False):
    """Fail closed on interface errors; do not score an unavailable run as a rejection."""
    results = []
    for i in range(0,len(points),60):
        chunk = points[i:i+60]
        program = forward.sample(files,chunk)
        if compact:
            program["compare_rows.py"] = program["compare_rows.py"].replace(
                "append(probe(point))", 'append(probe(point)["feasible"])')
        elif conjunction:
            program["compare_rows.py"] = program["compare_rows.py"].replace(
                "append(probe(point))", "append(all(probe(point).values()))")
        obs = lab_worker.run(program,"compare_rows",[],trace=False)
        part = forward.verdicts(obs,chunk)
        if part is None:
            return None
        results.extend(part)
    return results


def metrics(rows,observed,accepted):
    positives = [p for p,f in zip(rows,observed or []) if f]
    result = dict(size=len(rows),measured=observed is not None,
                  supported=len(positives) if observed is not None else None)
    if accepted is not None:
        present = set(map(tuple,rows)) & accepted
        result.update(valid=len(present),outside=len(accepted-present))
        if observed is not None:
            matched = set(map(tuple,positives))
            result.update(false_positive=len(matched-accepted),false_negative=len(present-matched),
                          first=tuple(positives[0]) in accepted if positives else None,
                          reverse=tuple(positives[-1]) in accepted if positives else None)
    return result


def verify_challenge(order,calls,graph,decision,files,grid,first,accepted):
    """Replay the decision from its own observations, then vary the public axes."""
    from cpe.studio import counterexample as ce
    from cross_contract188 import score

    anchor = decision["program"]
    node = graph.get(anchor)
    msg = ce.request(order,workshop.experiment_prompt)
    call, = [c for c in calls if c["node"]=="obligations"]
    source = msg["start"]+call["response"]["text"]
    require(node["kind"]=="obligations" and call["message"]==msg
            and node["value"]==dict(source=source,order=version(order),message=version(msg),
                                    checker=version(files),axes=version(grid)),"challenge inputs")
    history = iter(ordered(graph))
    require(any(n==node for n in history),"detached challenge")
    operations = []
    for n in history:
        if n["kind"]=="counterexample":
            break
        if n["kind"] in ("challenge-run","measurement"):
            operations.append(n)
    replay = iter(operations)

    def consume(kind,inputs):
        item = next(replay,None)
        require(item and item["kind"]==kind and
                item["value"]==dict(**inputs,result=item["value"]["result"]),"challenge operation")
        return item["value"]["result"]

    def sweep(code,axes):
        return consume("challenge-run",dict(program=anchor,code=version(code),axes=version(axes)))

    def observe(code,xs):
        return consume("measurement",dict(files={"probe.py":version(code)},entry="probe",xs=xs))

    report = ce.investigate(source,files,grid,first,sweep,observe)
    require(next(replay,None) is None and version(report)==version(decision["report"]),
            "challenge decision drift")
    info = dict(report=report,changed=first!=report["selected"],operations=len(operations))
    if accepted is not None:
        approved = [dict(zip(order["fields"],p,strict=True)) for p in accepted]
        info["valid"] = score(report,order,approved)
    if prod(map(len,grid))>BOUND:
        return info

    # The independent labels are used for scoring only. Workers get the public grid.
    points = list(map(list,product(*grid)))
    old = flags(files,False,points)
    tests = dict(prior=metrics(points,old,accepted))
    info["tests"] = tests
    for query in ("alone","both"):
        code = ce.program(source,files["probe.py"],query)
        check = finite.sweep(code,grid)
        observed = flags({"probe.py":code},False,points,conjunction=True) if check["ok"] else None
        tests[query] = metrics(points,observed,accepted)
        if observed is not None:
            require(sum(observed)==check["value"]["matched"] and
                    next((p for p,f in zip(points,observed,strict=True) if f),None)
                    ==check["value"]["first"],"challenge sweep drift")
        if query=="both" and check["ok"] and "joint" in report:
            require(report["joint"]==check["value"],"challenge counts changed")

    if old is not None:
        supports = [p for p,f in zip(points,old,strict=True) if f]
        require(len(supports)>1 and supports[0]==first,"old proposal drift")
        # Reversing the intersection alone would omit the fallback to the incumbent.
        def point(code,xs):
            return lab_worker.run({"probe.py":code},"probe",xs)
        reverse = ce.investigate(source,files,[a[::-1] for a in grid],supports[-1],
                                 finite.sweep,point)
        info["reverse"] = dict(prior=supports[-1],selected=reverse["selected"],
                               measured="joint" in reverse)
        if accepted is not None:
            info["reverse"]["valid"] = score(reverse,order,approved)
    return info


def collect(arm,key,accepted,programs,spaces):
    order,data,calls = receipts(ROOT,arm,key)
    if not data:
        return None
    graph = Lineage(**data["trial_graph"])
    graph.check()
    fields = order["fields"]
    final = design.read_design(order,data["current"])
    def valid(point):
        return tuple(point) in accepted if accepted is not None and point is not None else None

    row = dict(stop=data["stop"],checks=[],grids=[],sweeps=[],adoption=None)
    grid = first = selected = checker = None
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind in ("use-test","predicate"):
            compact = kind=="predicate"
            files = {"probe.py":v["source"]} if compact else v["files"]
            checker = version(files)
            programs[checker] = files,compact
            row["checks"].append(checker)
        if kind in ("comparison","draft-check"):
            require(version(graph.get(v["program"])["value"]["files"])==checker,
                    "wrong comparison program")
            row["trial"] = dict(type=kind,choice=v["choice"])
            if kind=="draft-check":
                require(v["rows"]=={"current":design.read_design(order,data["first"])}
                        and candidates.decide(v["checks"])==v["choice"],"draft mismatch")
                ref = v["samples"].get("current")
                if ref:
                    obs = graph.get(ref)["value"]
                    require(obs["files"]=={"probe.py":version(files["probe.py"])}
                            and obs["xs"]==[v["rows"]["current"][k] for k in fields]
                            and candidates.boolean(obs["result"])==v["checks"]["current"],
                            "draft measurement mismatch")
        if kind=="same-check":
            from cpe.studio import predict
            draft = design.read_design(order,data["first"])
            xs = [draft[k] for k in fields]
            others = predict.alternatives(files,xs,lab_worker.run)
            require(arm.startswith("basepredict") and row["trial"]["choice"]=="current"
                    and v==dict(first=xs,others=others,checker=version(files)),"alternative drift")
            info = row["alternative"] = dict(first=xs,others=others,valid=valid(xs))
            if accepted is not None and others is not None:
                info["others_valid"] = sum(map(valid,others))
        if kind=="predicted":
            p = graph.get(v["program"])
            msg = predict.request(order,workshop.experiment_prompt)
            call, = [c for c in calls if c["node"]=="predict"]
            source = msg["start"]+call["response"]["text"]
            require(others and p["kind"]=="predict" and msg==call["message"]
                    and p["value"]==dict(order=version(order),message=version(msg),source=source),
                    "prediction inputs")
            update = predict.reconsider(fields,xs,others,files,source,lab_worker.run)
            require(version(update)==version(v["report"]),"changed prediction")
            info.update(report=update,selected_valid=valid(update["selected"]),
                        reflected=update["selected"]==[final[k] for k in fields])
        if kind in ("domains","search-input"):
            axes = v["axes"] if kind=="domains" else v["grid"]
            usable = lab_worker.bounded(axes)
            if kind=="search-input":
                head = ground.HEADER+finite.unpack(fields)
                source = files["probe.py"]
                wrapper = finite.adapter(fields)+source.removeprefix(head)
                require(row["trial"]["choice"]=="none" and source.startswith(head)
                        and version(source)==v["source"] and version(wrapper)==v["wrapper"]
                        and usable==v["usable"],"detached reuse")
            grid = axes if usable else None
            row["grids"].append(dict(method=v.get("method","compact"),
                                     grid=version(axes),usable=usable))
            if usable:
                spaces[version(axes)] = axes
            first = selected = None
        if kind in ("sweep","reuse-result"):
            require(grid and checker and version(grid)==row["grids"][-1]["grid"],"missing axes")
            result = v["result"]
            step = dict(checker=checker,grid=version(grid),ok=result["ok"])
            if result["ok"]:
                counts = result["value"]
                first = selected = counts["first"]
                step.update(visited=counts["visited"],matched=counts["matched"],first=first)
            else:
                step.update(error=result["error"])
            row["sweeps"].append(step)
        if kind=="clauses":
            from cpe.studio import clauses
            from cross_clauses187 import compare
            call, = [c for c in calls if c["node"]=="clauses"]
            msg = clauses.request(order,workshop.experiment_prompt)
            program = clauses.combine(order,v["audit"],files["probe.py"])
            require(row["sweeps"][-1]["matched"]>1 and v["axes"]==version(grid)
                    and v["checker"]==checker and v["combined"]==version(program)
                    and v["message"]==version(msg) and call["message"]==msg
                    and v["audit"]==msg["start"]+call["response"]["text"],"audit inputs")
            row["audit"] = dict(checker=checker,grid=version(grid),program=version(node))
            if prod(map(len,grid))<=BOUND:
                row["audit"]["tests"] = compare(order,v["audit"],files,grid,accepted)
        if kind=="intersection":
            test = row["audit"]
            result = v["result"]
            common = result["value"]["first"] if result["ok"] else None
            require(v["prior"]==first and v["selected"]==(common or first)
                    and v["program"]==test["program"],"wrong reference")
            selected = v["selected"]
            test.update(ok=result["ok"],changed=selected!=first,
                        prior_valid=valid(first),selected_valid=valid(selected))
            if result["ok"]:
                test["counts"] = result["value"]
                if "tests" in test:
                    require(test["tests"]["both"]["supported"]==result["value"]["matched"],
                            "joint result drift")
            else:
                test.update(error=result["error"])
        if kind=="counterexample":
            require(arm.startswith("basecontrast") and row["grids"][-1]["method"]=="domains"
                    and row["sweeps"][-1]["matched"]>1 and "challenge" not in row,
                    "unexpected challenge")
            row["challenge"] = verify_challenge(order,calls,graph,v,files,grid,first,accepted)
            selected = v["report"]["selected"]
        if kind=="forward-choice":
            program = graph.get(v["program"])["value"]
            call, = [c for c in calls if c["node"]=="build-rows"]
            msg = forward.request(order,workshop.experiment_prompt)
            report = v["report"]
            require(checker==report["checker"] and call["message"]==msg
                    and program["order"]==version(order) and program["message"]==version(msg)
                    and program["source"]==msg["start"]+call["response"]["text"]
                    and report["producer"]==version(program["source"]),"proposal inputs")
            require(row["trial"]["choice"]=="none","unjustified generation")
            if arm.startswith("baseforward"):
                grid = first = None
            decision = forward.decide(report,grid,first)
            require(decision==v["decision"],"choice drift")
            selected = decision["selected"]
            points = report["rows"]
            info = dict(**decision,checker=checker,program=report["producer"],
                        grid=version(grid) if grid else None,selected_valid=valid(selected))
            if points is not None:
                info.update(support=metrics(points,report["flags"],accepted),
                            raw_first=valid(points[0]) if points else None,
                            raw_reverse=valid(points[-1]) if points else None)
            row["generation"] = info
        if kind=="rechecked":
            obs = graph.get(v["measurement"])["value"]
            require(obs["xs"]==selected==[v["row"][k] for k in fields]
                    and obs["files"]=={"probe.py":version(files["probe.py"])}
                    and candidates.boolean(obs["result"])=={"feasible":True},"recheck mismatch")
            row["adoption"] = dict(reflected=v["row"]==final,valid=valid(selected))
        if kind=="installation":
            row["installed"] = dict(active=v["proposal"]==v["active"],changed=v["changed"])
    return row


def study(private):
    results = decode(read(ROOT/"results.json"))
    tests = snapshot(private,results["criteria"]) if private else None
    arms = results["arms"]
    report = {}
    for key in next(iter(arms.values())):
        fields = receipts(ROOT,next(iter(arms)),key)[0]["fields"]
        accepted = None
        if tests:
            accepted = {tuple(r[k] for k in fields) for r in decode(tests[key+".exam.json"])}
        programs,spaces = {},{}
        traces = {a:collect(a,key,accepted,programs,spaces) for a in arms}
        matrix = {}
        for name,axes in spaces.items():
            size = prod(map(len,axes))
            measurements = {}
            meta = dict(size=size,checks=measurements)
            matrix[name] = meta
            if accepted is not None:
                meta["inside"] = sum(all(x in axis for x,axis in zip(row,axes,strict=True))
                                     for row in accepted)
                meta["outside"] = len(accepted)-meta["inside"]
            if size>BOUND:
                continue
            points = list(map(list,product(*axes)))
            for code,(files,compact) in programs.items():
                observed = flags(files,compact,points)
                info = metrics(points,observed,accepted)
                measurements[code] = info
                if observed is None:
                    continue
                positive = [p for p,f in zip(points,observed,strict=True) if f]
                info["initial"] = positive[0] if positive else None
                info["last"] = positive[-1] if positive else None
        pools = {}
        for arm,trace in traces.items():
            if not trace:
                continue
            for step in trace["sweeps"]:
                m = matrix[step["grid"]]["checks"].get(step["checker"])
                if step["ok"] and m and m["measured"]:
                    require(step["first"]==m["initial"] and step["matched"]==m["supported"]
                            and step["visited"]==m["size"],"aggregate drift")
            info = trace.get("generation")
            if not info:
                continue
            # Reverse the two observed sequences independently, without a new search.
            # Reverse grid = reverse each axis of its lexicographic product.
            grid = spaces.get(info["grid"])
            measured = matrix[info["grid"]]["checks"].get(info["checker"]) if grid else None
            _,data,_ = receipts(ROOT,arm,key)
            original, = [n["value"]["report"] for n in ordered(Lineage(**data["trial_graph"]))
                         if n["kind"]=="forward-choice"]
            points = original["rows"]
            if points:
                pool = pools.setdefault(version(points),dict(sources=[],checks={}))
                pool["sources"].append(arm)
                for code,(files,compact) in programs.items():
                    if code not in pool["checks"]:
                        obs = flags(files,compact,points)
                        pool["checks"][code] = metrics(points,obs,accepted)
                if original["flags"] is not None:
                    require(pool["checks"][info["checker"]]==info["support"],
                            "changed support on original proposals")
                info["inside"] = {name:sum(all(x in a for x,a in zip(p,axes,strict=True))
                                          for p in points)
                                  for name,axes in spaces.items()}
            variants = {}
            for flip_grid in (False,True):
                if flip_grid and (not measured or not measured["measured"]):
                    continue
                start = measured["last"] if flip_grid else info["first"]
                for flip_rows in (False,True):
                    offer = {k:v[::-1] if flip_rows and v else v for k,v in original.items()
                             if k in ("rows","flags")}
                    chosen = forward.decide(offer,grid,start)["selected"]
                    variants[("reverse" if flip_grid else "same")+"-"+
                             ("reverse" if flip_rows else "same")] = dict(
                                 changed=chosen!=info["selected"],selected=chosen is not None,
                                 valid=tuple(chosen) in accepted if chosen and accepted is not None else None)
            require(not variants["same-same"]["changed"],"original choice not reproduced")
            info["order"] = variants
        report[key] = dict(arms=traces,exchange=matrix,proposals=pools)
    return report


if __name__=="__main__":
    argv = sys.argv[1:]
    if argv and argv[-1] in ("--e187","--e189","--e191"):
        ROOT = Path("records")/argv.pop()[2:]
    sys.stdout.buffer.write(encode(study(Path(argv[0]) if argv else None)))
