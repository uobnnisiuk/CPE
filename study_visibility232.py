"""Replay observations and compare actual commissions only after sealing."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, construct, crosscheck, fragments, resolution, salvage
from cpe.studio.lineage import Lineage
from study_choices228 import compare, profile, rescore
from study_outcome import receipts
from study_workshop import ordered


def opportunities(order, mode, book, calls):
    if not book:
        return None
    drafts = book["attempts"]
    graph = Lineage(**book["trial_graph"])
    graph.check()
    active = mode.startswith(("basewatch","baserefocus"))
    panels, recovered, changes, views = [], [], [], {}

    def sample(job, source):
        if source not in views:
            views[source] = crosscheck.sample(job,source)
        return views[source]

    def events(kind):
        return [v["value"] for v in ordered(graph) if v["kind"]==kind]

    reports = []
    for i,d in enumerate(drafts):
        step = i+1
        if d["plan"]["route"]=="fragment":
            original = drafts[i-1]
            require(i and active and d["calls"]==original["calls"] and
                    fragments.first(order,original["text"],original["screen"])==d["text"],
                    "recovery drift")
            recovered.append(dict(step=step,source=i,observed=salvage.observed(d),
                                  selected=d["selected"]==step))
        if not i:
            continue
        live = drafts[d["base"]-1]
        comparable = (salvage.observed(live) and salvage.observed(d)
                      and live["trace"]["passed"]==d["trace"]["passed"])
        item = dict(step=step,base=d["base"],comparable=comparable,
                    selected=d["selected"]==step)
        if "comparison" in d:
            before = len(views)
            r = resolution.compare(order,live,d,sample)
            hold = r["decision"]=="protect"
            require(active and d["comparison"]==r and hold!=item["selected"],"decision drift")
            reports.append(dict(base=d["base"],step=step,hold=hold,report=r))
            item.update(decision=r["decision"],samples=len(views)-before)
            if "focus" in r:
                item["case"] = r["focus"]["case"]
        panels.append(item)
    require(reports==events("resolution") and len(recovered)==len(events("extraction"))<=1,
            "observation ledger")
    for event in events("attention"):
        source = drafts[event["source"]-1]
        live = drafts[event["base"]-1]
        previous = (drafts[source["base"]-1],source)
        name,note = resolution.redirect(order,live,construct.frontier(order,live),previous)
        index = source["calls"]
        message = calls[index]["message"]
        initial = branching.instructions(order,plan=dict(route="local",target=name))["text"]
        body = "\nOnly the function body remains to be completed. No other definitions."
        require(mode.startswith("baserefocus") and event["target"]==name and
                version(note)==event["packet"] and message["start"]=="def "+name+"(xs):\n"
                and message["text"]==(initial+note+body).replace("<|","< |"),"changed request")
        changes.append(dict(call=index+1,target=name,step=event["source"],bytes=len(note.encode())))
    require(len(changes)<=1,"repeated intervention")
    return dict(trials=panels,recovery=recovered,follow_up=changes,samples=len(views),
                executions=sum(v["executions"] for v in views.values()))


def report(root, exam=None):
    capacity = decode(read(root/"capacity.json"))
    movement = decode(read(root/"movement.json"))
    types = ("baseunit","basealone","basewatch","baserefocus")
    expected = {s+b for s in types for b in "ab"}
    require(movement.keys()==capacity["arms"].keys()==expected, "arm coverage")
    if exam:
        from studio_evidence import snapshot
        pins = decode(read(root/"results.json"))["criteria"]
        cases = decode(snapshot(exam,pins)["q1.exam.json"])
    arms,pairs,totals,inputs = {},{},set(),set()
    for mode,row in capacity["arms"].items():
        require(movement[mode].keys()=={"q1"},"order coverage")
        order,book,calls = receipts(root,mode,"q1")
        inputs.add(version(order))
        drafts = book["attempts"] if book else []
        scores = movement[mode]["q1"]
        totals.add(scores["cases"])
        if exam:
            arms[mode] = rescore(order,drafts,cases,scores)
        else:
            item = profile(root,mode,row,scores,drafts,calls)
            item["observations"] = observations = opportunities(order,mode,book,calls)
            for op in observations["follow_up"] if observations else []:
                item["slots"][op["call"]-1]["requested"] = op["target"]
            arms[mode] = item
    require(len(inputs)==len(totals)==1,"order or exam drift")
    result = dict(arms=arms,independent_cases=totals.pop())
    if not exam:
        for b in "ab":
            for i in (2,3):
                pairs[types[i]+b] = {s+b:compare(arms[s+b],arms[types[i]+b]) for s in types[:i]}
        result.update(pairs=pairs,public_cases=capacity["public_cases"])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[1:]))))
