"""Read after full replay. Count transfer, visible intermediate success and release separately."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import modeling, tables
from cpe.studio.lineage import Lineage
from study_workshop import ordered, report
from cross_modeling import arm


def verify_use(order, material, graph, node, calls):
    from cpe.studio.factsheet import render
    use = node["value"]
    source = graph.get(use["sheet"])["value"]
    link = graph.get(use["connection"])["value"]
    require(link["sheet"]==use["sheet"] and link["valid"] and link["plan"]["decision"]=="compose"
            and use["ids"]==list(dict.fromkeys(link["plan"]["use"].replace(","," ").split())),
            "changed selection")
    candidate, = [d for d in material["attempts"] if d["plan"]["route"]=="assemble-facts"
                  and version(node) in graph.get(d["candidate"])["parents"]]
    call = calls[candidate["calls"]-1]
    raw = call["response"]["text"]
    items = {k:source["items"][k] for k in use["ids"]}
    product,used = render(raw,items,order)
    require(call["node"]=="assemble-facts" and version(raw)==use["template"] and
            version(call["message"]["text"])==use["message"] and used==use["substitutions"]
            and version(product)==use["product"] and product==candidate["text"],
            "reference substitution drift")
    return dict(draft=candidate["number"], selected=use["ids"], substituted=used,
                retained_verbatim=material["current"]==product, evidence=use["sheet"])


def account(order, material, events, assembly=False):
    if not material:
        return dict(blocked=True)
    view = modeling.attachment_view(order)
    instruments = {v.identity for v in tables.DEVICES.values()}
    receipts = [e["details"] for e in events if e["event"]=="Tool"
                and e["details"]["device"] in instruments]
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    g = Lineage(**material["trial_graph"])
    g.check()
    audit = dict(table_eligible=bool(view), tables=[],laboratory=[],choices=[],reviews=[],returns=[])
    pos = 0
    for node in ordered(g):
        k,x = node["kind"],node["value"]
        if k=="table-trial":
            item = x["entry"]
            data = item["data"]
            method,program = data["method"],data["program"]
            require(x["g1"]==version(order) and view is not None and
                    item==tables.record(view,method,program,data["hypothesis"],data["result"]),
                    "wrong scope")
            first,again = receipts[pos:pos+2]
            pos += 2
            for r in (first,again):
                require(r["device"]==tables.DEVICES[method].identity and
                        r["inputs"]==version([view,program]),"instrument mismatch")
            require(data["result"]==first["result"] and x["repeat"]==version(again["result"])
                    and x["stable"]==(first["result"]==again["result"]), "measurement drift")
            details = data["result"]
            audit["tables"].append(dict(op=method,status=details["status"],stable=x["stable"],
                       changed=details.get("changed_on_removal"),reads=details.get("read"),
                       runs=sum(r["result"].get("executions",0) for r in (first,again)),
                       ref=version(node)))
            if assembly:
                audit["tables"][-1]["operation"] = version([view,method,program,details,again["result"]])
        elif k=="model-choice":
            audit["choices"].append((x["plan"] or {}).get("method","invalid"))
        elif k=="model-review":
            audit["reviews"].append((x["review"] or {}).get("decision","invalid"))
        elif k=="measurement":
            audit["laboratory"].append(x["result"]["ok"])
        elif k=="fragments":
            from cpe.studio.factsheet import pool
            require(x==pool(order,g,x["origin"]),"source sheet drift")
            audit["pool"] = dict(origin=x["origin"],items=len(x["items"]),withheld=x["withheld"])
        elif k=="connection":
            audit["connection"] = dict(valid=x["valid"],decision=(x["plan"] or {}).get("decision"))
        elif k=="assembly-use":
            audit["returns"].append(verify_use(order,material,g,node,calls))
        elif k=="model-return":
            evidence = g.get(x["measurement"])
            if evidence["kind"]=="table-trial":
                v = evidence["value"]
                require(v["stable"] and v["entry"]["data"]["result"]["status"]=="sensitive",
                        "unmatched table")
            else:
                require(evidence["kind"]=="measurement" and evidence["value"]["result"]["ok"],
                        "failed probe")
            children = [d for d in material["attempts"] if d["plan"]["route"]=="apply-model"
                        and version(node) in g.get(d["candidate"])["parents"]]
            candidate = None
            if children:
                d, = children
                c = calls[d["calls"]-1]
                msg = c["message"]["text"]
                base = calls[0]["message"]["text"]
                require(c["node"]=="apply-model" and msg.startswith(base) and
                        version(msg[len(base):])==x["packet"],"different writing context")
                candidate = d["number"]
            audit["returns"].append(dict(evidence=x["measurement"],kind=evidence["kind"],
                                           draft=candidate,remaining=x["remaining"]))
    require(len(receipts)==pos,"unmatched measurements")
    return audit


def repeat_scores(previous, outcomes, key):
    """Compare grades only for identical bytes and the same acceptance contract."""
    earlier = decode(read(Path("records")/previous/"results.json"))
    exam = key+".exam.md"
    require(earlier["criteria"][exam]==outcomes["criteria"][exam],"criterion drift")
    def unique(campaign):
        rows = {}
        for mode,runs in campaign["arms"].items():
            for name,trial in runs[key]["grades"].items():
                if name.startswith("trial"):
                    item = dict(votes=trial["votes"],passed=trial["passed"])
                    found = rows.setdefault(trial["product"],dict(grade=item,appearances=[]))
                    require(found["grade"]==item,"vote drift within one review")
                    found["appearances"].append([mode,name])
        return rows
    a,b = unique(earlier),unique(outcomes)
    return {p:dict(earlier=a[p],later=b[p],same=a[p]["grade"]==b[p]["grade"])
            for p in sorted(a.keys() & b.keys())}


def summary(eras):
    buckets, pairs = defaultdict(Counter),defaultdict(Counter)
    total, extra, products, tasks = Counter(), Counter(), {}, {}
    fresh = defaultdict(Counter)
    for era in eras:
        assembly = arm(Path(era)) in ("composefacts","recompose")
        if assembly:
            seen = {entry["sha256"] for p in Path("examples").glob("e[0-9]*/manifest.json")
                    if p.parent.name[1:].isdigit() and int(p.parent.name[1:])<int(era[1:])
                    for entry in decode(read(p))["orders"]}
        root = Path("records")/era
        outcomes = decode(read(root/"results.json"))
        data = report(era)
        require(data==decode(read(root/"workshop.json")), "workshop drift")
        diag = decode(read(root/"matched.json"))
        matched = decode(read(root/"matched-votes.json"))["estimates"]
        require(matched.keys()==diag["pairs"].keys(),"unpaired estimates")
        for s in diag["samples"].values():
            extra.update(calls=1, input=s["input"], output=s["output"], wall_ns=s["wall_ns"])
        for key,item in data["orders"].items():
            sha = item["signatures"][0]["order"]
            require(sha not in tasks and item["same_first"],"duplicate or unmatched")
            task = tasks[sha] = dict(key=key, cohort=era,arms={})
            if assembly:
                known = sha in seen
                reference = {("e125","v2"):"e124", ("e128","b3"):"e126"}.get((era,key))
                require(known==bool(reference),"unexpected prior order")
                if known:
                    require(digest(read(Path("examples")/reference/(key+".json")))==sha,"reproduction drift")
                    if era=="e128":
                        task["rescored"] = repeat_scores(reference,outcomes,key)
                task["reproduction"] = known
            if era=="e124":
                known = digest(read(Path("examples/e123/u1.json")))==sha
                require(known==(key=="u1"),"reproduction cohort")
                task["reproduction"] = known
            for mode,s in item["arms"].items():
                grade = outcomes["arms"][mode][key]
                with ZipFile(root/(mode+".zip")) as z:
                    raw = z.read(key+"/input.json")
                    require(digest(raw)==sha,"wrong order")
                    job = key+"/runs/job/"
                    m = decode(z.read(job+"g3.json"))["material"]
                    events = list(map(decode,z.read(job+"events.jsonl").splitlines()))
                rec = account(decode(raw),m,events,assembly)
                if era=="e124" or assembly:
                    rec["steps"] = [dict(node=x["node"],identity=version(
                        {k:x[k] for k in ("message","seed","maximum","state","response")}))
                        for x in (e["details"] for e in events if e["event"]=="Inference")]
                require(m or "first" not in grade["grades"],"unaccounted initial draft")
                if mode==arm(Path(era)):
                    applied = [r["draft"] for r in rec.get("returns",[]) if r["draft"] is not None and (not assembly or "substituted" in r)]
                    if key in matched:
                        pair = diag["pairs"][key]
                        require(applied==[pair["number"]],"wrong applied draft")
                        trial = grade["grades"]["trial"+str(pair["number"])]
                        require(trial["product"]==pair["sha"],"wrong observed product")
                        rec["paired_drafts"] = {"draft":pair["number"],
                              "reconstructed" if assembly else "observed":trial["passed"],
                              **{k:v["passed"] for k,v in matched[key].items()}}
                    else:
                        require(not applied,"unpaired application")
                for i in range(1,s["versions"]+1):
                    trial = grade["grades"]["trial"+str(i)]
                    require(products.setdefault((sha,trial["product"]),trial["passed"])==trial["passed"],
                            "same order and text but different grade")
                rec.update(initial=s["initial"],qualified=s["qualified"],delivered=s["shipped"],
                           selected=s.get("selected"),stop=s["stop"])
                if era=="e128":
                    rec["first_action"] = next(iter(s.get("actions",[])),None)
                    rec["intervention_path"] = ("unchanged" if "pool" not in rec else
                                  "kept" if s["stop"]=="keep" else
                                  "submitted" if s["stop"]=="reconstructed" else "fallback")
                task["arms"][mode] = rec
                count = Counter(runs=1, shipped=int(s["shipped"]), any_pass=int(bool(s["qualified"])),
                                initial=int(bool(s["initial"])),drafts=s["versions"],
                                initial_and_shipped=int(bool(s["initial"]) and s["shipped"]),
                                missed=int(bool(s["qualified"]) and not s["shipped"]),
                                table_attempts=len(rec.get("tables",[])),wall_ns=s["elapsed_ns"],
                                exam_ns=grade["exam_ns"],cpu_ns=grade["cpu_ns"])
                count.update({k:grade["usage"][k] for k in ("calls","tools","input_tokens",
                               "output_tokens","intervention","inference_ns","test_ns")})
                buckets[mode].update(count)
                total.update(count)
                if assembly and not task["reproduction"]:
                    fresh[mode].update(count)
            if era=="e124" or assembly:
                modes = ("carry",arm(Path(era))) if assembly else ("relational","carry")
                left,right = (task["arms"][m] for m in modes)
                a,b = left["steps"],right["steps"]
                shared = next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
                task["shared_calls"] = shared
                task["same_table_trials"] = left.get("tables")==right.get("tables")
                if assembly:
                    task["same_operations"] = ([r["operation"] for r in left.get("tables",[])]==
                                               [r["operation"] for r in right.get("tables",[])])
                name = "reproduction" if task["reproduction"] else "transfer"
                pairs[name].update(orders=1,initial=int(bool(left["initial"])),
                    before=int(left["delivered"]), after=int(right["delivered"]),
                    lost=int(left["delivered"] and not right["delivered"]),
                    rescued=int(right["delivered"] and not left["delivered"] and not left["initial"]))
                if assembly:
                    pairs[name].update(lost_first=int(bool(left["initial"]) and not right["delivered"]))
                    comparison = right.get("paired_drafts")
                    if comparison:
                        linked, = [r for r in right["returns"] if "substituted" in r]
                        pairs[name].update(
                            reconstructed=1, with_substitution=int(bool(linked["substituted"])),
                            reconstructed_passed=int(comparison["reconstructed"]),
                            retained_and_shipped=int(linked["retained_verbatim"] and right["delivered"]),
                            direct_passed=int(comparison["direct"]), audience_passed=int(comparison["audience"]),
                            only_reconstruction_passed=int(comparison["reconstructed"] and
                                                           not any(m["passed"] for m in matched[key].values())))
                        if "unselected" in comparison:
                            pairs[name].update(unselected_passed=int(comparison["unselected"]))
            for left,right in (("openlab","catalog"),("catalog","modeling"),("openlab","modeling"),
                               ("catalog","relational"),("relational","carry"),("carry","composefacts"),("carry","recompose")):
                if left not in item["arms"] or right not in item["arms"]:
                    continue
                a,b = (item["arms"][k]["shipped"] for k in (left,right))
                initial = item["arms"][left]["initial"] is True
                pairs[left+"_"+right].update(orders=1,initial=int(initial),before=int(a),after=int(b),
                   lost=int(a and not b),added=int(b and not a),rescued=int(b and not a and not initial),
                   initially_passed_unshipped_after=int(initial and not b))
    total.update(unique=len(products),unique_passed=sum(products.values()))
    output = dict(orders=tasks, production=total, by_mode=buckets, paired=pairs, diagnostic=extra)
    if fresh:
        output["transfer_costs"] = fresh
    return output


if __name__=="__main__":
    eras = sys.argv[1:]
    require(eras in (["e121"],["e122"],["e123"],["e124"],["e121","e122"],
                     ["e125"],["e126"],["e125","e126"],["e127"],["e128"]),"cohort")
    sys.stdout.buffer.write(encode(summary(eras)))
