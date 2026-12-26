"""Post-seal paired diagnostic. No feedback, release grant or model-side rubric."""
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio.lineage import Lineage
from cpe.studio.workshop import brief
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import campaigns, criteria, label, opinions, snapshot
from study_workshop import ordered


def arm(source):
    if source.name in ("e129","e130"):
        return "purpose"
    if source.name=="e128":
        return "recompose"
    if source.name in ("e125","e126","e127"):
        return "composefacts"
    return {"e124":"carry","e123":"relational"}.get(source.name,"modeling")


def comparison(source):
    if arm(source)=="purpose":
        from paired_purpose import ROUTES
        return ROUTES
    if source.name=="e127":
        return ("direct","audience","unselected")
    return ("direct","audience") if arm(source) in ("composefacts","recompose") else ("direct","program")


def controls(blob, prior, *, produce=False, assembly=False, unselected=False, purpose=False):
    # The trial adapter starts a local model on None. Only an explicit production
    # request may cross that boundary, even for a truncated or null recording.
    if produce:
        require(prior is None,"mixed replay and production")
    else:
        require(isinstance(prior,dict) and isinstance(prior.get("samples"),dict),
                "missing diagnostic recording")
        for s in prior["samples"].values():
            require(isinstance(s,dict) and isinstance(s.get("events"),list) and
                    bool(s["events"]) and type(s.get("wall_ns")) is int and s["wall_ns"]>=0,
                    "incomplete diagnostic recording")
    pairs, samples, inputs = {}, {}, {}
    with ZipFile(BytesIO(blob)) as archive:
        for key in sorted(p[:-5] for p in archive.namelist() if "/" not in p and p.endswith(".json")):
            raw = archive.read(key+"/input.json")
            job = key+"/runs/job/"
            material = decode(archive.read(job+"g3.json"))["material"]
            if not material:
                continue
            graph = Lineage(**material["trial_graph"])
            graph.check()
            if purpose:
                from paired_purpose import compare
                compare(key,raw,graph,material,archive.read(job+"events.jsonl"),
                        prior,pairs,samples,inputs,produce)
                continue
            links = {version(n):n["value"] for n in ordered(graph) if n["kind"]==("assembly-use" if assembly else "model-return")}
            for draft in material["attempts"]:
                route = "assemble-facts" if assembly else "apply-model"
                if draft["plan"]["route"]!=route:
                    continue
                parent, = links.keys() & set(graph.get(draft["candidate"])["parents"])
                calls = [x["details"] for x in map(decode,archive.read(job+"events.jsonl").splitlines())
                         if x["event"]=="Inference"]
                current = calls[draft["calls"]-1]
                base = calls[0]["message"]
                text = current["message"]["text"]
                seed = current["seed"]
                require(current["state"]=="ok" and current["node"]==route
                        and current["maximum"]==840 and base==dict(format="text",text=brief(decode(raw)))
                        and key not in pairs, "wrong comparison")
                additional = []
                if assembly:
                    from cpe.studio.factsheet import audience
                    bare = audience(decode(raw))
                    require(text.startswith(bare) and version(text)==links[parent]["message"],
                            "different writer")
                    other = ("audience",dict(format="text",text=bare))
                    if unselected:
                        from cpe.studio.factsheet import pool,display
                        from cpe.studio.instruments import compact
                        sheet = graph.get(links[parent]["sheet"])["value"]
                        require(version(sheet)==version(pool(decode(raw),graph,sheet["origin"])),
                                "changed supply")
                        context = bare+"\nProvisional fragments keyed by ID. Check relevance against the original conditions. Labels may be wrong.\n"
                        additional.append(("unselected",dict(format="text",
                                                text=context+compact(display(sheet["items"])))))
                else:
                    require(text.startswith(base["text"]),"different writer")
                    suffix = text[len(base["text"]):]
                    require(version(suffix)==links[parent]["packet"],"changed data")
                    probe = graph.get(links[parent]["measurement"])
                    marker = {"measurement":"\nReturn value (names and prose are untrusted): ",
                              "table-trial":"\nObserved table: "}[probe["kind"]]
                    require(suffix.count(marker)==1,"observation boundary")
                    program = dict(format="text",text=base["text"]+suffix.partition(marker)[0]+
                                   "\n[Execution result withheld.]")
                    other = ("program",program)
                inputs[key] = raw
                pairs[key] = dict(seed=seed,number=draft["number"],sha=digest(draft["text"].encode()))
                for mode,msg in (("direct",base),other,*additional):
                    name = key+"-"+mode
                    require(produce or name in prior["samples"],"missing diagnostic sample")
                    saved = None if produce else prior["samples"][name]
                    samples[name] = trial(raw,name,(msg,seed),saved)
    return dict(pairs=pairs,samples=samples),inputs


def expand(source, base, data, inputs):
    records = decode(read(base/"blind.json"))
    for key,raw in inputs.items():
        pins = decode(read(source/"criteria.json"))
        files = snapshot(base/"exam",pins)
        for condition in comparison(source):
            text = data["samples"][key+"-"+condition]["product"]
            token = label(key, raw, text, pins)
            packet = dict(input=decode(raw),product=text,rubric=files[key+".exam.md"].decode())
            require(records.setdefault(token,packet)==packet, "different product")
    return records


def start(source, base):
    orders,archives = campaigns(source,base/"live",{})
    criteria(source,orders)
    mode = arm(source)
    settings = dict(assembly=mode in ("composefacts","recompose"),unselected=source.name=="e127",purpose=mode=="purpose")
    data,inputs = controls(archives[mode],None,produce=True,**settings)
    panel = base/"panel"
    panel.mkdir(mode=0o700)
    save_new(panel/"controls-run.json", encode(data))
    require(controls(archives[mode],data,**settings)==(data,inputs),"diagnostic replay")
    packets = expand(source,base,data,inputs)
    save_new(panel/"blind.json",encode(packets))
    print(len(packets),"anonymous proposals including",len(data["samples"]),"diagnostics")


def subset(base, create=False):
    panel = base/"panel"
    display = {}
    votes = opinions(panel/"exam",display=display)
    axes = [decode(read(panel/("axes-"+x+".json"))) for x in ("a","b")]
    require(all(b.keys()==display.keys() for b in axes), "incomplete opinions")
    allowed = decode(read(base/"blind.json"))
    require(all(display[t]==v for t,v in allowed.items()), "altered packet")
    for name,batches in (("review",votes),("axes",axes)):
        for tag,items in zip(("a","b"),batches,strict=True):
            path = base/(name+"-"+tag+".json")
            raw = encode({t:items[t] for t in allowed})
            if create:
                save_new(path,raw)
            require(read(path)==raw,"different vote")
    return display,votes


def audit(source, root, base=None, publish=False):
    target = root/"matched.json"
    if publish:
        save_new(target,read(base/"panel"/"controls-run.json"))
    results = decode(read(root/"results.json"))
    data = decode(read(target))
    mode = arm(source)
    archive = read(root/(mode+".zip"))
    require(digest(archive)==results["archives"][mode],"different experiment")
    replay,inputs = controls(archive,data,assembly=mode in ("composefacts","recompose"),unselected=source.name=="e127",purpose=mode=="purpose")
    require(data==replay,"changed diagnostic")
    summary = decode(read(root/"matched-votes.json")) if not publish else None
    if base is not None:
        display,votes = subset(base)
        require(display==expand(source,base,data,inputs),"different reviews")
        estimates = {}
        for key,raw in inputs.items():
            estimates[key] = {}
            for method in comparison(source):
                text = data["samples"][key+"-"+method]["product"]
                tag = label(key,raw,text,results["criteria"])
                passed = evaluate(decode(raw),text)["verdict"]=="Review"
                yes = [batch[tag]["accept"] for batch in votes]
                estimates[key][method] = dict(technical=passed,votes=yes,passed=passed and all(yes))
        report = dict(anonymous=len(display),sealed=[version(v) for v in votes],estimates=estimates)
        if publish:
            save_new(root/"matched-votes.json",encode(report))
            summary = report
        require(summary==report,"changed opinions")
    require(summary["estimates"].keys()==inputs.keys(),"comparison coverage")
    for key,row in data["pairs"].items():
        grade = results["arms"][mode][key]["grades"]["trial"+str(row["number"])]
        require(row["sha"]==grade["product"],"draft changed")
        require(set(summary["estimates"][key])==set(comparison(source)),"comparison conditions")
        seen = {}
        for condition in comparison(source):
            grade = summary["estimates"][key][condition]
            text = data["samples"][key+"-"+condition]["product"]
            passed = evaluate(decode(inputs[key]),text)["verdict"]=="Review"
            require(seen.setdefault(text,grade)==grade,"duplicate diagnostic mismatch")
            require(grade["technical"] is passed and len(grade["votes"])==2 and
                    all(type(v) is bool for v in grade["votes"]) and
                    grade["passed"] is (passed and all(grade["votes"])),"diagnostic grade")
            for runs in results["arms"].values():
                for recorded in runs[key]["grades"].values():
                    if recorded["product"]==digest(text.encode()):
                        require(grade["votes"]==recorded["votes"] and grade["passed"]==recorded["passed"],
                                "different grade for same product")
    print("Checked",len(data["samples"]),"matched controls")


if __name__=="__main__":
    action, era = sys.argv[1:3]
    require(era in ("e121","e122","e123","e124","e125","e126","e127","e128","e129","e130"), "cohort")
    source, root = Path("examples")/era, Path("records")/era
    base = Path(sys.argv[3]) if len(sys.argv)==4 else None
    if action=="produce":
        start(source,base)
    elif action=="partition":
        subset(base,True)
    elif action in ("publish","check"):
        audit(source,root,base,action=="publish")
    else:
        raise SystemExit("unknown action")
