"""Post-seal accounting. Distinguish observable opportunities, new requests and retention."""
from pathlib import Path
import sys

from cpe.plant import Halt, decode, encode, read, require, version
from cpe.studio import runtime, salvage, workshop
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_choices228 import compare, profile, rescore
from study_outcome import receipts
from study_workshop import ordered


def opportunities(order, mode, book, calls):
    if not book:
        return None
    drafts = book["attempts"]
    graph = Lineage(**book["trial_graph"])
    graph.check()
    active = mode.startswith(("basecollect","baseresume"))
    limits = runtime.allocation(mode)
    ledger, continued, joins = [], [], []
    for pos,d in enumerate(drafts):
        if not pos or d["plan"]["route"]!="direct":
            continue
        held = drafts[d["base"]-1]
        entry = dict(step=pos+1, base=held["number"], call=d["calls"])
        ledger.append(entry)
        if d["selected"]==pos+1:
            entry["result"] = "whole kept"
            continue
        if not all(map(salvage.observed,(held,d))):
            entry["result"] = "not observed"
            continue
        def passed(trial,key):
            return {t["case"] for t in trial["trace"]["conditions"]
                    if t["name"]==key and t["result"]=="passed"}
        gain, conflict = [], []
        for api in order["api"]:
            key = api["name"]
            before, after = passed(held,key), passed(d,key)
            if before<after:
                gain.append(key)
            elif after-before and before-after:
                conflict.append(key)
        entry.update(gain=sorted(gain),conflict=sorted(conflict))
        if not gain:
            entry["result"] = "within function" if conflict else "no increase"
            continue
        option = next(salvage.joins(order,held,d),None)
        if not option:
            entry["result"] = "incompatible dependencies"
            continue
        edit,raw = option
        require(edit["roots"]==sorted(gain),"root drift")
        remaining = limits["calls"]-d["calls"]
        if len(drafts[:pos+1])+remaining>=workshop.LIMIT or d["tools"]+remaining+2>limits["tools"]:
            entry["result"] = "reserved"
            continue
        try:
            text = content(raw,order)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            entry["result"] = "outside contract"
            continue
        if any(a["text"]==text for a in drafts[:pos+1]):
            entry["result"] = "duplicate"
            continue
        if not active:
            entry["result"] = "control"
            continue
        nxt = drafts[pos+1] if pos+1<len(drafts) else None
        if not nxt or nxt["plan"]["route"]!="collect":
            entry["result"] = "not attempted"
            continue
        plan, = (graph.get(p) for p in graph.get(nxt["candidate"])["parents"]
                 if graph.get(p)["kind"]=="collection")
        expected = dict(edit=edit,active=d["base"],source=pos+1,product=version(text),reserved=remaining)
        deps = {held["decision"],d["decision"]} | {held["sources"][k] for k in edit["retain"]}
        deps.update(d["sources"][k] for k in edit["take"])
        require(plan["value"]==expected and deps.issubset(plan["parents"])
                and nxt["text"]==text and nxt["base"]==d["base"] and nxt["calls"]==d["calls"],
                "disconnected transfer")
        joins.append(nxt)
        installed = nxt["selected"]==pos+2
        require(installed==(salvage.observed(nxt) and bool(nxt["added"]) and not nxt["lost"]),
                "transfer gate changed")
        entry.update(result="installed" if installed else "rejected",assembled=pos+2,
                     retained=nxt["selected"],product=version(text),reserved=remaining,
                     added=nxt["added"],lost=nxt["lost"])
    require(len(joins)==sum(d["plan"]["route"]=="collect" for d in drafts),"unexpected transfer")
    done = 0
    for node in ordered(graph):
        if node["kind"]=="retention":
            done += 1
        if node["kind"]!="unresolved":
            continue
        prior = drafts[:done]
        live = prior[prior[-1]["selected"]-1]
        installed = [d for d in joins if d["number"]<=done and d["number"]==d["selected"]]
        target,msg,ids = salvage.unresolved(order,prior,live,installed)
        value = node["value"]
        require(value==dict(target=target or "all",active=live["number"],cases=ids,
                            message=version(msg)) and {d["decision"] for d in prior}.issubset(node["parents"]),
                "missing history")
        used = [c for c in calls if c["message"]==msg]
        require(len(used)==1 and not continued and mode.startswith("baseresume"),"wrong request")
        call, = used
        response = call.get("response",{})
        if response:
            require(response["prompt"]==version(runtime.adapter(mode).prompt(msg)),"prompt drift")
        item = next((d for d in drafts[done:] if d["calls"]==call["number"]),None)
        if item:
            require(item["base"]==live["number"] and version(node) in graph.get(item["candidate"])["parents"]
                    and item["plan"]==dict(route="resume",target=target or "all"),"unbound change")
        continued.append(dict(**value,call=call["number"],prompt=response.get("prompt"),
                              attempted=item["number"] if item else None,
                              changed=item["text"]!=live["text"] if item else None,
                              installed=item["number"]==item["selected"] if item else None))
    return dict(proposals=ledger,follow_up=continued)


def report(root, exam=None):
    capacity = decode(read(root/"capacity.json"))
    movement = decode(read(root/"movement.json"))
    types = ("baseunit","basealone","basecollect","baseresume")
    expected = {s+b for s in types for b in "ab"}
    require(movement.keys()==capacity["arms"].keys()==expected, "arm coverage")
    if exam:
        from studio_evidence import snapshot
        pins = decode(read(root/"results.json"))["criteria"]
        cases = decode(snapshot(exam,pins)["q1.exam.json"])
    arms,pairs,totals = {},{},set()
    for mode,row in capacity["arms"].items():
        order,book,calls = receipts(root,mode,"q1")
        drafts = book["attempts"] if book else []
        scores = movement[mode]["q1"]
        totals.add(scores["cases"])
        if exam:
            arms[mode] = rescore(order,drafts,cases,scores)
        else:
            item = profile(root,mode,row,scores,drafts,calls)
            item["transfer"] = observations = opportunities(order,mode,book,calls)
            for op in observations["follow_up"] if observations else []:
                item["slots"][op["call"]-1]["requested"] = op["target"]
            arms[mode] = item
    require(len(totals)==1,"exam coverage")
    result = dict(arms=arms,independent_cases=totals.pop())
    if not exam:
        for b in "ab":
            for i in (2,3):
                pairs[types[i]+b] = {s+b:compare(arms[s+b],arms[types[i]+b]) for s in types[:i]}
        result.update(pairs=pairs,public_cases=capacity["public_cases"])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[1:]))))
