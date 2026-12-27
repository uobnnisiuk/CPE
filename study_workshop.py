"""After replay only: compare actual first calls, observations and independent outcomes.

No heuristic decides that different code implements a different principle.
See the research notes for the examination of each transferred solution.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.lineage import Lineage
from study_freedom import summarize
from study_redesign import study


def receipt(root, mode, key, grade, cost, curve):
    with ZipFile(root/(mode+".zip")) as archive:
        prefix = key+"/runs/job/"
        manifest = decode(archive.read(prefix+"manifest.json"))

        def document(name):
            raw = archive.read(prefix+name)
            require(digest(raw)==manifest[name], "ledger binding")
            return raw

        raw = archive.read(key+"/input.json")
        objective = decode(document("objective.json"))
        require(objective.pop("mode") == mode, "wrong mode")
        reach = root.name in ("e149","e150","e160")
        if reach:
            from cpe.studio.runtime import allocation
            expected = (("isolateunit","renewlong","learnlong") if root.name=="e160"
                        else ("progressive","reconstruct"))
            require(mode in expected and
                    objective["limits"]==allocation(mode),"unregistered reach budget")
            limits = objective.pop("limits")
        material = decode(document("g3.json"))["material"]
        events = list(map(decode,document("events.jsonl").splitlines()))
    calls = [r["details"] for r in events if r["event"] == "Inference"]
    meters = [r["details"] for r in events if r["event"] == "Tool"]
    labs = [m for m in meters if m["device"]=="workbench/1"]
    first = {k:v for k,v in calls[0].items() if k!="elapsed_ns"} if calls else {}
    sig = dict(order=digest(raw), installation=version(objective), initial=version(first),
               initial_product=grade["grades"].get("first",{}).get("product"))
    if reach:
        sig.update(limits=limits)
    row = dict(initial=cost["first"], shipped=cost["delivered"], calls=len(calls),
               tools=len(meters), stop=cost["terminal"], total_tokens=cost["used"]["tokens"],
               elapsed_ns=cost["resources"]["wall_ns"], interventions=cost["resources"]["intervention"],
               experiments=len(labs), reproducible=sum(r["result"]["ok"] for r in labs),
               worker_runs=sum(r["result"]["executions"] for r in labs),
               changes_observed=sum(bool(r["result"].get("trace")) for r in labs),
               generation_limits=cost["capped"], versions=0, qualified=[], routes=[])
    if not material:
        require(not row["shipped"],"no material")
        return sig, row
    ledger = Lineage(**material["trial_graph"])
    ledger.check()
    attempts = material["attempts"]
    qualified = [t for t in curve["trials"] if t["passed"]]
    used = [n["value"] for n in ledger.nodes.values() if n["kind"]=="measurement"]
    require(Counter(version(v["result"]) for v in used) ==
            Counter(version(r["result"]) for r in labs), "experiment provenance")
    contrast = [n["value"] for n in ledger.nodes.values() if n["kind"]=="contrast"]
    paired = []
    for c in contrast:
        if c.keys()=={"profile","prior","program","replay"}:
            # A separate forward model may return quantities rather than API results.
            profile,prior,program,replay = [ledger.get(c[k]) for k in
                                            ("profile","prior","program","replay")]
            require(profile["kind"]=="prefix" and program["kind"]=="replay-source"
                    and prior["kind"]==replay["kind"]=="measurement"
                    and prior["value"]["xs"]==replay["value"]["xs"]==program["value"]["input"]
                    ==profile["value"]["result"]["value"]["sample"],"different replay input")
            paired.append(dict(entry="probe",profile=c["profile"],prior=c["prior"],
                               replay=c["replay"],executed=replay["value"]["result"]["ok"]))
            continue
        def matched(report):
            return any(v["entry"]==c["entry"] and v["xs"]==c["case"]["args"][0] and
                       version(v["result"])==version(report) for v in used)
        a,b = c["original"],c["alternate"]
        require(matched(a) and matched(b),"different witness")
        paired.append(dict(entry=c["entry"], comparable=a["ok"] and b["ok"],
            before_matches=version(a["value"])==version(c["case"]["expected"]) if a["ok"] else None,
            after_matches=version(b["value"])==version(c["case"]["expected"]) if b["ok"] else None))
    row.update(stop=material["stop"], versions=len(attempts), selected=attempts[-1]["selected"],
               unique_products=len({version(t["text"]) for t in attempts}),
               qualified=[t["step"] for t in qualified],
               reached={k:qualified[0][k] for k in ("calls","tokens","elapsed_ns")} if qualified else None,
               routes=[t["plan"]["route"] for t in attempts], contrasts=paired,
               actions=[n["value"]["action"] if n["value"] else "invalid"
                        for n in ordered(ledger) if n["kind"]=="action"])
    require(not row["shipped"] or row["selected"] in row["qualified"], "bad release")
    return sig, row


def ordered(ledger):
    # Reconstruct time order from the first parent. G3 keys are sorted at rest.
    ends = [n for n in ledger.nodes.values() if n["kind"]=="stop"]
    require(len(ends)==1, "terminal")
    path = []
    node = ends[0]
    while node["parents"]:
        require(len(path)<len(ledger.nodes),"cycle")
        path.append(node)
        node = ledger.get(node["parents"][0])
    require(node["kind"]=="order" and len(path)+1==len(ledger.nodes), "history")
    return reversed(path)


def report(era):
    root = Path("records")/era
    records = decode(read(root/"results.json"))
    costs, curves = summarize(root), study(root)
    require(encode(curves)==read(root/"curve.json"),"curves changed")
    orders, outcomes, totals = {},Counter(),Counter()
    for key, arms in costs["orders"].items():
        pair, signatures = {},[]
        for mode in decode(read(Path("examples")/era/"manifest.json"))["modes"]:
            cost = arms[mode]
            sig, item = receipt(root,mode,key,records["arms"][mode][key],
                                cost,curves["arms"][mode][key])
            signatures.append(sig)
            pair[mode] = item
            for field in ("calls","tools","input_tokens","output_tokens","intervention","wall_ns"):
                totals[field] += cost["resources"][field]
        same = None
        require(len({s["order"] for s in signatures})==1 and
                len({s["installation"] for s in signatures})==1, "unmatched installations")
        a = next(iter(pair.values()))
        if len(pair)>=2:
            same = (all(all(s[k]==signatures[0][k] for k in ("initial","initial_product"))
                        for s in signatures) and a["initial"] is not None)
            if same:
                require(all(a["initial"]==r["initial"] for r in pair.values()),"different initial assessment")
        winners = [name for name,v in pair.items() if v["shipped"]]
        if len(pair)>2:
            outcome = "+".join(winners) or "none"
        else:
            outcome = ("both" if len(winners)==2 else winners[0]+"_only" if winners else "neither")
        outcomes.update([outcome])
        outcomes.update(orders=1,matched=int(bool(same)),
                        first=int(bool(same) and a["initial"] is True),
                        missed_winner=sum(bool(v["qualified"]) and not v["shipped"] for v in pair.values()))
        orders[key] = dict(same_first=same, signatures=signatures, arms=pair, outcome=outcome)
        if era=="e160":
            require(list(pair)==["isolateunit","renewlong","learnlong"]
                    and signatures[1]["limits"]==signatures[2]["limits"]!=signatures[0]["limits"],
                    "reach arms or limits")
            orders[key].update(same_limits=False,matched_limits=["renewlong","learnlong"])
        if era in ("e149","e150"):
            require(set(pair)=={"progressive","reconstruct"},"reach arms")
            orders[key].update(same_limits=False)
    return dict(orders=orders, outcomes=outcomes, resources=totals)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(sys.argv[1])))
