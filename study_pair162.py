"""After sealing, separate measured rows, exposure to them, and actual edits."""
import sys
from pathlib import Path

from cpe.plant import decode, encode, read, require, version
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from cpe.studio.relay import clip
from study_outcome import receipts
from study_workshop import ordered


def safe(s):
    return s.replace("<|", "< |")


def window(value, length, rows):
    raw = safe(clip(compact(value), length))
    return raw, dict(clipped=len(compact(value))>length, rows=len(rows),
                     whole_rows=sum(safe(compact(r)) in raw for r in rows))


def timeline(data, calls, reveal):
    graph = Lineage(**data["trial_graph"])
    graph.check()
    lookup = {d["candidate"]: d for d in data["attempts"]}
    records, memory = [], []
    requests = iter(c for c in calls if c["state"]=="ok" and c["node"] in ("intervene","retry"))
    previous = trial = None
    for node in ordered(graph):
        kind, item = node["kind"], node["value"]
        if kind in ("intervention","scope"):
            call = next(requests)
            planning = kind=="intervention"
            require(call["node"]==("intervene" if planning else "retry"),"wrong stage")
            text = call["message"]["text"]
            draft = lookup[item["base"]]
            rec = dict(number=call["number"],seed=call["seed"],maximum=call["maximum"],
                       stage=call["node"],product=version(draft["text"]),base=draft["number"],
                       request=version(call["message"]),reply=version(call["response"]["text"]),
                       capped=call["response"]["limit"])
            records.append(rec)
            if planning or not (item["stalled"] and item["stalled"]%3==0):
                rows = [r for a in memory[-2:] if a["experiment"] for r in a["experiment"]["runs"]]
                prior, rec["history"] = window(memory[-2:],1200,rows)
                if planning:
                    require(text.endswith("Previous trials (provisional): "+prior),"wrong experiment history")
                else:
                    require("\nEarlier trials, tentative: "+prior+"\nCurrent code:\n" in text,"wrong edit history")
            else:
                require("Earlier trials, tentative:" not in text,"unexpected memory")
            if not planning:
                unit = item["unit"] or ""
                require(version(call["message"])==item["message"],"different edit")
                rec["unit"] = item["unit"]
                if trial:
                    evidence = dict(selected=draft["number"],passed=draft["trace"]["passed"],
                                    issue=draft["screen"]["errors"][:2],most_recent=previous,
                                    trial=trial)
                    packet, rec["exposure"] = window(evidence,2700,trial["runs"])
                    before,marker,tail = text.partition("\nEvidence on this version: ")
                    suffix="\nCompare actual operations with the specification."
                    require(marker and tail.startswith(packet+suffix),"wrong evidence")
                    hidden = dict(evidence,trial=dict(trial,runs=[]))
                    masked = before+marker+safe(clip(compact(hidden),2700))+tail[len(packet):]
                    rec["without_rows"] = version(dict(call["message"],text=masked))
        if kind=="intervention-result":
            report = item["report"]
            rec["experiment"] = dict(plan=version(report["hypothesis"]),rows=len(report["runs"]),
                                     report=version(report),successful=sum(r["ok"] for r in report["runs"]),
                                     results=version([graph.get(r)["value"]["result"] for r in item["measurements"]]))
            trial = report if reveal else dict(report,runs=[])
        if kind=="discard":
            rec["discarded"] = True
            trial = None
        if kind=="effect":
            live,proposal = lookup[item["active"]],lookup[item["proposal"]]
            previous = dict(proposal=proposal["number"],selected=live["number"],gained=item["gain"],
                            lost_if_used=proposal["lost"],errors=proposal["screen"]["errors"][:2])
            summary = None
            if trial:
                summary = dict(draft=trial["draft"],prediction=trial["hypothesis"],
                               runs=[{k:v for k,v in r.items() if k!="changes"} for r in trial["runs"]])
            memory.append(dict(effect=previous,unit=unit,experiment=summary))
            rec.update(proposed=version(proposal["text"]),active=version(live["text"]),
                       changed=item["changed"],gain=item["gain"],lost_if_used=proposal["lost"])
            trial = None
    require(next(requests,None) is None,"incomplete timeline")
    return records


def compare(a,b):
    for left,right in zip(a,b):
        if left==right:
            continue
        fields = ["stage","seed","maximum","product","request","reply","proposed","active"]
        common = {f:left[f]==right[f] for f in fields if f in left and f in right}
        return dict(call=left["number"],same=common,only_new_rows_in_prompt=(
            "without_rows" in right and left["request"]!=right["request"]
            and left["request"]==right["without_rows"]))
    return {"equal_through":min(len(a),len(b)),"same_length":len(a)==len(b)}


def probe_differences(a, b):
    """Distinguish raw changes, executable structure and a witnessed output difference."""
    from ast import parse, dump
    from cpe.studio.lab_worker import run

    changed = []
    for left,right in zip(a["attempts"],b["attempts"]):
        if left["text"]==right["text"]:
            continue
        same = dump(parse(left["text"])) == dump(parse(right["text"]))
        changed.append(dict(draft=left["number"],same_ast=same))
    # This contrast was chosen only after reviewing both sealed products.
    witnesses = []
    for n in [1,3,6,7,9,12]:
        for xs,entry in [([3],"scan_log"),([2,0,3],"scan_log"),([], "shelf_order"),
                         ([3,2,3,-1,3,0],"shelf_order")]:
            row = dict(draft=n,xs=xs,entry=entry)
            for name,data in [("planonly",a),("observedpair",b)]:
                source = data["attempts"][n-1]["text"]
                result = run({"product.py":source},entry,xs,trace=False)
                require(result["ok"] and result["executions"]==2,"unreproducible use")
                row[name] = result["value"]
            witnesses.append(row)
    return dict(text_changes=changed,after_seal=witnesses)


def study(root):
    result = {}
    for key in decode(read(root/"results.json"))["arms"]["planonly"]:
        arms, drafts = {}, []
        for mode in ("planonly","observedpair"):
            _,data,calls = receipts(root,mode,key)
            drafts.append(data)
            arms[mode] = timeline(data,calls,mode=="observedpair") if data else []
        result[key] = dict(arms=arms,first_difference=compare(*arms.values()),
                           products=probe_differences(*drafts))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e162"))))
