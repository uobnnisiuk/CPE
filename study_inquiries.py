"""After verification only. Attribute inquiries to actual prompts and charges."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from study_relay import charges, fingerprint
from study_workshop import ordered


def inspect(archive, key, grade, summary):
    prefix = key+"/runs/job/"
    sealed = archive.read(prefix+"manifest.json")
    require(digest(sealed)==grade["manifest"],"unbound ledger")
    def get(name):
        raw = archive.read(prefix+name)
        require(digest(raw)==decode(sealed)[name],"record changed")
        return raw

    material = decode(get("g3.json"))["material"] or {}
    events = list(map(decode,get("events.jsonl").splitlines()))
    requests = [e["details"] for e in events if e["event"]=="Inference"]
    main, side, usage = [], [], grade["usage"]
    for r in requests:
        (side if r["node"].startswith("side-") else main).append(r)

    ledger = Lineage(**material["trial_graph"]) if material else None
    rows, previous, totals = [], {}, Counter()
    if ledger:
        ledger.check()
        for node in ordered(ledger):
            if node["kind"] != "inquiry":
                continue
            data = node["value"]
            ref, control = data["branch"],data["control"]
            n = control["turn"]
            prior, cumulative = previous.get(ref,(0,Counter()))
            cumulative.update(data["spent"])
            require(n==prior+1 and dict(cumulative)==control["total"],"turn accounting")
            previous[ref] = n,cumulative
            totals.update(data["spent"])
            result = ledger.get(data["operation"])
            if control["state"]=="observed":
                require(result["kind"]=="measurement" and result["value"]["result"]["ok"],
                        "unsupported observation")
            def occurrence(obj):
                return [c["number"] for c in main if obj and
                        compact(obj).replace("<|","< |") in c["message"]["text"]]
            report = data["finding"]
            rows.append(dict(branch=ref, turn=n, state=control["state"], costs=data["spent"],
                             raw_chars=data["available"], sent_chars=len(compact(report)) if report else 0,
                             control_in_calls=occurrence(control), transmitted_in_calls=occurrence(report)))

    branch = charges(side,totals["tools"] if material else None)
    if material:
        require(all(totals[k]==v for k,v in branch.items()), "side costs")
    else:
        require(not grade["file"],"missing evidence")
    total = charges(requests,usage["tools"])
    require(total["input"]==usage["input_tokens"] and total["output"]==usage["output_tokens"],
            "unknown charges")
    return dict(initial_call=fingerprint(requests[0]) if requests else None,
                first=summary["initial"], qualified=summary["qualified"], shipped=summary["shipped"],
                actions=summary.get("actions",[]), total=total, side=branch,
                main=charges(main,total["tools"]-totals["tools"] if material else None),
                max_main_input=max((r.get("count",0) for r in main), default=0),
                wall_ns=summary["elapsed_ns"], inquiries=rows)


def prefix(key,era,mode):
    root = Path("records")/era
    with ZipFile(root/(mode+".zip")) as z:
        prefix = key+"/runs/job/"
        raw = z.read(key+"/input.json")
        calls = [e["details"] for e in map(decode,z.read(prefix+"events.jsonl").splitlines())
                 if e["event"]=="Inference"]
    return dict(order=digest(raw), first=[fingerprint(x) for x in calls[:2]],
                first_experiment=next((c["number"] for c in calls if c["node"]=="side-experiment"),None))


def report(era="e111"):
    require(era in ("e111","e113"),"cohort")
    root = Path("records")/era
    grades = decode(read(root/"results.json"))
    summary = decode(read(root/"workshop.json"))
    orders = {}
    for mode in grades["arms"]:
        with ZipFile(root/(mode+".zip")) as z:
            for key,grade in grades["arms"][mode].items():
                row = inspect(z,key,grade,summary["orders"][key]["arms"][mode])
                if era=="e113":
                    before,after = prefix(key,"e111","steer"),prefix(key,era,mode)
                    row["commission_match"] = before==after and before["first_experiment"]==3
                orders.setdefault(key,{})[mode] = row
    return orders


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(*sys.argv[1:])))
