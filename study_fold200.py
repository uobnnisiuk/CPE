"""Offline paired comparison, after sealed production and release replay.

Reconstruct proposed source as text. Keeping a block is not evidence of
equal behavior or independent acceptance. Edit base and active draft may differ.
"""
from pathlib import Path
import sys

from cpe.plant import Halt, encode, require, version
from cpe.studio import bindings, foldwork, links
from cpe.studio.work import content
from study_fit196 import trimming
from study_outcome import receipts
import study_preparation193 as baseline
from study_workshop import Lineage, ordered


STYLES = ("unit","fold")
MODES = ["baseunita","basefolda","basefoldb","baseunitb"]
PAIRS = (("unit","fold"),)


def render(order,model,adapter=bindings):
    source = adapter.render(order,model)
    if source is None:
        return None
    try:
        return content(source,order)
    except Halt as exc:
        if str(exc)!="unusable draft":
            raise
        return None


def actions(order,drafts,nodes,calls,adapter=bindings):
    trim = trimming(drafts,nodes)
    original = drafts[1 if trim and trim["source"]==1 else 0]["selected"]
    scans = [n for n in nodes if n["kind"]=="scan"]
    proposals = [c for c in calls if c["node"] in ("scan","change-scan") and c["state"]=="ok"]
    trials = [d for d in drafts if d["plan"]["route"]=="scan"]
    by_call = {d["calls"]:d for d in trials}
    by_ref = {version(n):n for n in nodes}
    models,rows,edits = {},[],[]
    require(len(scans)==len(proposals) and len(trials)==len(by_call),"scan coverage")
    for node,call in zip(scans,proposals,strict=True):
        value = node["value"]
        index,base = call["number"],value["base"]
        reply = call["response"]["text"]
        require(value["call"]==index==len(rows)+2 and 1<=base<=len(drafts)
                and drafts[base-1]["calls"]<index,"scan timing")
        prior = drafts[base-1]
        require(prior["decision"] in node["parents"] and prior["screen"]["verdict"]!="Pass",
                "unbound scan base")
        if call["node"]=="scan":
            require(call["message"]==adapter.prompt(order) and not rows and base==original,
                    "scan prompt drift")
            slot,model = "all",adapter.parse(order,reply)
        else:
            require(base in models and rows[-1].get("step")==base,"missing model predecessor")
            require(call["message"]==foldwork.revision(order,models[base],prior["screen"],adapter),
                    "scan revision drift")
            change = links.read_reply(reply,("slot","replacement"))
            slot,model = "",None
            if change and change["slot"] in adapter.KEYS and type(change["replacement"]) is str:
                slot = change["slot"]
                model = dict(models[base],**{slot:change["replacement"]})
        require(value["slot"]==slot and value["model"]==model,"changed model or slot")
        text = render(order,model,adapter)
        tested = by_call.pop(index,None)
        repeated = text is not None and any(
            d["calls"]<index and d["text"]==text for d in drafts)
        status = "invalid" if text is None else "repeat" if repeated else "test"
        require(value["status"]==status and bool(tested)==(status=="test"),"scan disposition")
        row = dict(call=index,base=base,slot=slot,status=status,
                   model=version(model) if model is not None else None)
        if tested:
            step = tested["number"]
            require(tested["text"]==text and version(node) in by_ref[tested["candidate"]]["parents"],
                    "scan integration drift")
            models[step] = model
            before = set(prior["trace"]["passed"])
            after = set(tested["trace"]["passed"])
            row.update(step=step,active_before=tested["base"],selected=tested["selected"],
                       public=tested["screen"]["verdict"],added=tested["added"],lost=tested["lost"],
                       gained_from_base=sorted(after-before),lost_from_base=sorted(before-after))
        rows.append(row)
    require(not by_call,"unattributed scan candidate")
    scopes = [n["value"] for n in nodes if n["kind"]=="scope"]
    retries = [c for c in calls if c["node"]=="retry" and c["state"]=="ok"]
    for scope,call in zip(scopes,retries,strict=True):
        require(version(call["message"])==scope["message"] and
                version(call["response"]["text"])==scope["response"],"unbound fallback repair")
        edits.append(dict(target=scope["unit"],original=scope["message"],sent=scope["message"]))
    return dict(trim=trim,scans=rows,edits=edits)


def binding(root,mode,key,adapter=bindings):
    result = baseline.binding(root,mode,key)
    if mode[4:-1]=="unit":
        return result
    order, data, calls = receipts(root,mode,key)
    if data:
        graph = Lineage(**data["trial_graph"])
        graph.check()
        nodes = list(ordered(graph))
        result.update(actions(order,data["attempts"],nodes,calls,adapter))
    return result


def report(root):
    return baseline.report(root,styles=STYLES,modes=MODES,pairs=PAIRS,bind=binding)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
