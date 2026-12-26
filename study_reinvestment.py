"""Offline trajectory after an independent replay. Never score semantic use by text overlap."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio.instruments import compact
from cpe.studio.reinvest import show
from cpe.studio.runtime import allocation
from study_relay import charges, fingerprint
from study_workshop import ordered


def inspection(g3, events, grades):
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    phases = {}
    for name, stages in (("decision",{"allocate","next","design-contrast"}), ("interpret",{"compare-test","finish-check"}),
                         ("experiment",{"design-test","prototype","save","build-contrast"})):
        phases[name] = [c for c in calls if c["node"] in stages]
    phases["other"] = [c for c in calls if not any(c in rows for rows in phases.values())]
    spending = {name:charges(values,0) for name,values in phases.items()}
    for values in spending.values():
        del values["tools"]
    usage = grades["usage"]
    require(sum(s["calls"] for s in spending.values())==usage["calls"] and
            sum(s["output"]+s["input"] for s in spending.values())==
            usage["input_tokens"]+usage["output_tokens"],"token accounting")
    report = dict(spending=spending,wall_ns=grades["elapsed_ns"],tools=usage["tools"],
                  first=fingerprint(calls[0]) if calls else None,delivered=bool(grades["file"]))
    m = g3["material"]
    if not m:
        require(not report["delivered"],"missing work")
        return report
    graph = Lineage(**m["trial_graph"])
    graph.check()
    steps, receipts, probes, applied = [], [], [], []
    for node in ordered(graph):
        x = node["value"]
        kind = node["kind"]
        if kind=="allocation":
            decision = x["decision"] or {}
            steps.append(dict(remaining=x["state"]["remaining"],base=x["state"]["version"],
                        options=x["state"]["options"],action=decision.get("activity","invalid")))
        elif kind=="measurement":
            probes.append(dict(entry=x["entry"],result="ran" if x["result"]["ok"] else
                               x["result"].get("error","unknown"),source=x["files"]))
        elif kind=="appraisal":
            evidence = graph.get(x["measurement"])["value"]
            source = graph.get(x["source"])["value"]["text"]
            require(evidence["files"]=={"inquiry.py":version(source)} and
                    evidence["result"]["ok"],"unrelated apparatus")
            receipts.append(dict(choice=(x["judgment"] or {}).get("choice","invalid"),
                                 measured=x["measurement"], alternatives=x["options"]))
        elif kind=="application":
            item = dict(remaining=x["remaining"],base=x["base"],action=x["activity"],
                        receipt=x["appraisal"],transfer=False)
            if x["appraisal"]:
                appraisal = graph.get(x["appraisal"])["value"]
                program = graph.get(appraisal["source"])["value"]["text"]
                obs = graph.get(appraisal["measurement"])["value"]["result"]
                require(appraisal["judgment"]["choice"]=="use","unselected reading")
                details = show(program,obs)
                item.update(experiment=appraisal["measurement"], characters=len(details))
                index = allocation("reinvest")["calls"]-x["remaining"]["calls"]
                c = next((c for c in calls[index:] if c["state"]=="ok"),None)
                if c:
                    msg = c["message"]["text"]
                    require(c["node"]=="apply" and details.replace("<|","< |") in msg and
                            compact(appraisal["judgment"]).replace("<|","< |") in msg,
                            "observation not delivered")
                    item.update(transfer=True,call=c["number"])
            item["link"] = version(node)
            applied.append(item)
        elif kind=="contrast-series":
            source=graph.get(x["source"])["value"]["text"]
            conditions=graph.get(x["design"])["value"]["cases"]
            for row,ref in zip(x["rows"],x["measurements"]):
                reading=graph.get(ref)["value"]
                require(reading["files"]=={"inquiry.py":version(source)} and
                        reading["xs"]==row["xs"] and reading["result"]["ok"] and
                        version(reading["result"]["value"])==version(row["measured"]),
                        "wrong trial pair")
            delivered=[]
            if x["complete"]:
                require([r["xs"] for r in x["rows"]]==conditions and
                        len(x["rows"])==len(x["measurements"]),"incomplete set")
                delivered=[c["number"] for c in calls if c["node"]=="compose"
                           and compact(x["rows"]).replace("<|","< |") in c["message"]["text"]]
            receipts.append(dict(complete=x["complete"],observed=len(x["rows"]),
                    measured=version(node),sent=delivered,distinct=len({version(r["measured"])
                                                                        for r in x["rows"]})))
        elif kind=="production":
            item=dict(remaining=x["remaining"],receipt=x["receipt"],transfer=False,link=version(node))
            if x["receipt"]:
                series=graph.get(x["receipt"])["value"]
                require(series["complete"],"used failed series")
                n=allocation("varylab")["calls"]-x["remaining"]["calls"]
                call=next((c for c in calls[n:] if c["state"]=="ok"),None)
                if call:
                    require(call["node"]=="compose" and
                            compact(series["rows"]).replace("<|","< |") in call["message"]["text"],
                            "absent inputs")
                    item.update(transfer=True,call=call["number"])
            applied.append(item)
    for t in m["attempts"][1:]:
        app = [a for a in applied if a["link"] in graph.get(t["candidate"])["parents"]]
        if not app:
            continue
        row, = app
        require(row.get("base",t["base"])==t["base"] and (not row["transfer"] or row["call"]==t["calls"]),
                "wrong application")
        row.update(created=t["number"],selected=t["selected"],
                   changed=t["text"]!=m["attempts"][t["base"]-1]["text"],
                   independent=grades["grades"]["trial"+str(t["number"])]["passed"])
    report.update(stop=m["stop"],allocations=steps,observations=probes,
                  interpretations=receipts,applications=applied,
                  selected=m["attempts"][-1]["selected"],
                  draft_pass=[grades["grades"]["trial"+str(t["number"])]["passed"]
                              for t in m["attempts"]])
    return report


def report(era):
    root = Path("records")/era
    r = decode(read(root/"results.json"))
    out = {}
    for mode, grades in r["arms"].items():
        require(digest(read(root/(mode+".zip")))==r["archives"][mode],"wrong archive")
        with ZipFile(root/(mode+".zip")) as z:
            for key, grade in grades.items():
                prefix=key+"/runs/job/"
                raw=z.read(prefix+"manifest.json")
                require(digest(raw)==grade["manifest"],"unbound evidence")
                manifest=decode(raw)
                def get(name):
                    buf=z.read(prefix+name)
                    require(digest(buf)==manifest[name],"manifest drift")
                    return buf
                out.setdefault(key,{})[mode]=inspection(decode(get("g3.json")),
                       list(map(decode,get("events.jsonl").splitlines())),grade)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(sys.argv[1])))
