"""python3 -B study_opportunity227.py

Use E190–226 baseunit transcripts as inputs to the local decision loop. Stop
before consuming a changed request. Screens and replies are archived facts, not
new runs. "same" means replayable through the old endpoint. "at_risk" counts
old deliveries with a displaced opportunity, never predicted losses.
"""
from collections import Counter
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

from cpe.plant import Halt, decode, digest, encode, read, require, version
from cpe.studio import branching, construct, runtime, workshop
from cpe.studio.work import content
from study_outcome import receipts


class Diverged(Exception): pass


def replay(order, book, calls, objective, style, block):
    mode = "base"+style+block
    device, limits = runtime.adapter(mode), runtime.allocation(mode)
    require(book and device.profile==objective["installation"] and limits==objective["limits"]
            and objective["seed"]==runtime.OPERATING[mode][2], "different installation")
    totals, history, subjects = Counter(), [], []
    cell = SimpleNamespace(style=style, mode="isolateunit", totals=totals, inference_limits=limits)
    drafts = book["attempts"]
    require(len(calls)==len(drafts), "unpaired calls")

    def current():
        return history[history[-1]["selected"]-1]

    def put(kind, data, *parents):
        if kind=="subject":
            subjects.append((totals["calls"],data))
        return version(data)

    def infer(node, role, message, maximum):
        i = totals["calls"]
        require(i<len(calls), "exhausted transcript")
        c = calls[i]
        require(c["node"]==node and c["state"]=="ok" and c["seed"]==objective["seed"]+i
                and c["maximum"]==maximum, "different slot")
        if c["message"]!=message:
            require(subjects and subjects[-1][0]==i, "unattributed request")
            s = subjects[-1][1]
            require(s["ordinary"]==drafts[i]["plan"]["target"] and
                    (s["target"]!=s["ordinary"] or s["shown"] in ("cases","both")), "unbound change")
            raise Diverged(dict(status="changed", prefix=i, seed=c["seed"],
                                **{k:s[k] for k in ("reason","target","ordinary","source","shown")}))
        r = c["response"]
        require(r["seed"]==c["seed"] and r["prompt"]==version(device.prompt(message)), "different prompt")
        totals.update(calls=1,input_tokens=r["input"],output_tokens=r["output"])
        return r["text"]

    def integrate(text, route, target="", parent=None):
        if target:
            d = current()
            ordered = branching.files(d["text"],d["trace"]["calls"])
            text = workshop.combine(dict(units=ordered),target,text)
        d = drafts[len(history)]
        require(d["plan"]==dict(route=route,target=target or "all") and content(text,order)==d["text"]
                and d["calls"]==totals["calls"] and d["base"]==(current()["number"] if history else None),
                "different assembly")
        history.append(d)
        totals.update(tools=1)
        return d

    integrate(content(infer("draft","L1",branching.instructions(order),1600),order),"direct")
    try:
        construct.replicate(cell,order,current,put,integrate,infer,history=history)
    except Diverged as change:
        return change.args[0]
    require(len(history)==len(calls) and current()["text"]==book["current"], "incomplete replay")
    return dict(status="same", prefix=len(history), unchanged_choices=len(subjects))


def report():
    rows, totals = {}, {s:Counter(uncertain=0,at_risk=0,unresolved=0) for s in ("redirect","evidence")}
    for n in range(190,227):
        root = Path("records")/f"e{n}"
        if not any((root/f"baseunit{block}.zip").exists() for block in "ab"):
            continue
        results = decode(read(root/"results.json"))
        for block in "ab":
            mode = "baseunit"+block
            archive = root/(mode+".zip")
            require(digest(read(archive))==results["archives"][mode], "archive drift")
            for key,old in results["arms"][mode].items():
                order,book,calls = receipts(root,mode,key)
                if order["kind"]!="library":
                    continue
                with ZipFile(archive) as z:
                    objective = decode(z.read(key+"/runs/job/objective.json"))
                row = rows[f"e{n}/{key}/{mode}"] = {}
                for style in ("unit",*totals):
                    try:
                        require(style=="unit" or row["unit"]["status"]=="same", "control not replayable")
                        row[style] = replay(order,book,calls,objective,style,block)
                    except Halt as exc:
                        row[style] = dict(status="uncertain", issue=str(exc))
                row["old_delivered"] = old["file"] is not None
                require(not row["old_delivered"] or old["grades"]["current"]["passed"], "delivery drift")
                for style,counts in totals.items():
                    entry = row[style]
                    counts[entry["status"]] += 1
                    if entry["status"]=="changed":
                        counts[entry["reason"]] += 1
                    if row["old_delivered"]:
                        counts["old_delivered"] += 1
                        counts[{"same":"replayable","changed":"at_risk","uncertain":"unresolved"}[entry["status"]]] += 1
    return dict(runs=len(rows), totals=totals, rows=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
