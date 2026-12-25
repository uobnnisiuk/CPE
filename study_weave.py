"""Order/experiment pairing across E84 & E86. Feed no results back to the controller."""
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio.weave import inputs
from study_freedom import summarize


def record(era, mode):
    root = Path("records",era)
    per = summarize(root)["orders"]["writing"][mode]
    results = decode(read(root/"results.json"))
    grades = results["arms"][mode]["writing"]["grades"]
    with ZipFile(root/(mode+".zip")) as z:
        raw = z.read("writing/input.json")
        order = decode(raw)
        prefix = "writing/runs/job/"
        material = decode(z.read(prefix+"g3.json"))["material"]
        events = [decode(s) for s in z.read(prefix+"events.jsonl").splitlines()]
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    first = [version([c.get(k) for k in ("node","seed","message","device","maximum","response")])
             for c in calls[:3]]
    units, work, positions = [], [], []
    if material:
        book = material["attempts"]
        graph = Lineage(**material["trial_graph"])
        graph.check()
        chosen = book[book[-1]["selected"]-1]
        for h in material["workspace"]["history"]:
            if h["operation"]=="develop":
                st = h["observation"]
                work.append(dict(action=graph.get(st["question"])["value"]["action"],
                                 result=st["result"], decision=st.get("method")))
                if st["observation"]:
                    index = inputs(order,graph,st["observation"])
                    positions.append(version(index))
        if "development" in chosen:
            dev = chosen["development"]
            for step in dev["finding"]["steps"]:
                src = step.get("passage")
                if not src:
                    continue
                slot = step["result"]
                if slot not in dev["slots"]:
                    continue
                node = graph.get(dev["slots"][slot])
                detail = node["value"]
                require(detail["references"]==[src] and detail["text"] in material["current"],
                        "unbound text")
                source = inputs(order,graph,step["observation"])[src]
                units.append(dict(slot=slot,kind=step["method"],file=source["file"],
                                  offset=source["offset"],passage=version(source["quote"]),
                                  used=version(detail["text"])))
    return dict(era=era,mode=mode,contract=digest(raw),exam=results["criteria"]["writing.exam.md"],
                allocation=per["limits"],first_calls=first,index=sorted(set(positions)),
                activity=work,selected_units=units,distinct_files=len({u["file"] for u in units}),
                initial=grades.get("first"),selected=grades.get("current"),
                delivered=per["delivered"],resources=per["resources"])


def compare(old,new):
    a,b = record(old,"pieces"),record(new,"weave")
    require(all(a[k]==b[k] for k in ("contract","exam","allocation")),"different conditions")
    matching = sum(1 for i in range(1,4) if len(a["first_calls"])>=i
                   and a["first_calls"][:i]==b["first_calls"][:i])
    return dict(control=a,treatment=b,equal_opening_calls=matching,
                same_excerpts=bool(a["index"]) and a["index"]==b["index"])


if __name__=="__main__":
    known = compare("e84","e86x")
    new = compare("e86","e86")
    require(known["control"]["contract"]!=new["control"]["contract"],"repeated order")
    sys.stdout.buffer.write(encode(dict(known=known,unseen=new)))
