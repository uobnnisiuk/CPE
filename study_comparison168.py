"""Replay G3 after sealing. A match on an example is not proof of learning."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import branching, construct
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


def movement(before, after):
    # Do not silently convert a skipped, refused or timed-out run to a negative.
    events = {k:[] for k in ("gain","loss","kept","different_failure_display",
                             "same_failure_display","incomplete")}
    for a,b in zip(before,after,strict=True):
        require((a["id"],a["name"],a["case"])==(b["id"],b["name"],b["case"]), "condition drift")
        x,y = a["result"],b["result"]
        if "unobserved" in (x,y):
            status = "incomplete"
        elif x=="passed":
            status = "kept" if y=="passed" else "loss"
        elif y=="passed":
            status = "gain"
        else:
            status = "same_failure_display" if x==y else "different_failure_display"
        events[status].append(a["id"])
    return events


def follow(order, material, calls, row):
    if not material:
        return dict(stop=row["usage"]["reason"], delivered=False, trials=[], comparisons=[])
    drafts = material["attempts"]
    by_id = {d["candidate"]:d for d in drafts}
    graph = Lineage(**material["trial_graph"])
    graph.check()
    versions, sent = [], {}
    retries = iter(c for c in calls if c["node"]=="retry" and c["state"]=="ok")
    active = last = packet = None
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="comparison":
            old, alt, live = (by_id[v[k]] for k in ("base","proposal","active"))
            require(alt is last and old["number"]==alt["base"] and
                    live["number"]==active==alt["selected"] and
                    {old["candidate"],alt["decision"],live["candidate"]}<=set(node["parents"]),
                    "stale proposal")
            text = construct.comparison_prompt(live,old,alt)
            require(version(text)==v["packet"],"feedback changed")
            fields = decode(text.split("\n",3)[2].encode())
            ids = {(r["name"],r["case"]):r["id"] for r in old["trace"]["conditions"]}
            visible = [ids[r["function"],r["example"]] for r in fields["examples"]]
            packet = dict(ref=version(node), visible=visible,
                          text=text, draft=alt["number"], selected=active)
        elif kind=="scope":
            c = next(retries)
            require(c["seed"] not in sent and version(c["message"])==v["message"]
                    and version(c["response"]["text"])==v["response"]
                    and by_id[v["base"]]["number"]==active,"wrong creation")
            if packet:
                text = packet.pop("text")
                require(packet.pop("ref") in node["parents"] and
                        text.replace("<|","< |") in c["message"]["text"],"not supplied")
                packet.update(seed=c["seed"], unit=v["unit"], source="\nActive code:" in text,
                              diff="\nLast change" in text, rejected=packet["draft"]!=active)
                sent[c["seed"]] = packet
                packet = None
        elif kind=="retention":
            d = drafts[len(versions)]
            grade = row["grades"]["trial"+str(d["number"])]
            require(v["selected"]==d["selected"] and d["decision"]==version(node)
                    and d["base"]==active and d["trace"]==branching.trace(order,d["screen"])
                    and grade["product"]==digest(d["text"].encode()),"selection drift")
            call = calls[d["calls"]-1]
            seed = call["seed"]
            item = dict(draft=d["number"],seed=seed,base=active,selected=d["selected"],
                        passed=d["trace"]["passed"],unit=d["plan"]["target"],after_seal=grade["passed"])
            if active:
                base = drafts[active-1]
                item["delta"] = movement(base["trace"]["conditions"],d["trace"]["conditions"])
                item["changed"] = d["text"]!=base["text"]
            if seed in sent:
                e = sent[seed]
                e["next"] = d["number"]
                e["selected_after"] = d["selected"]
                if e["rejected"]:
                    # Repeating a gain does not imply that the rejected code caused it.
                    e["recovered_by_selected"] = sorted(set(versions[-1]["delta"]["gain"]) &
                        set(drafts[d["selected"]-1]["trace"]["passed"]))
            versions.append(item)
            active,last = d["selected"],d
    require(packet is None and next(retries,None) is None and len(versions)==len(drafts)
            and drafts[active-1]["text"]==material["current"],"incomplete timeline")
    return dict(stop=material["stop"],delivered=bool(row["file"]),trials=versions,
                comparisons=list(sent.values()))


def report(root):
    arms = decode(read(root/"results.json"))["arms"]
    control,test = decode(read(root/"campaign.json"))["modes"]
    require([control,test] in (["isolateunit","comparetrial"],["renewlong","comparelong"])
            and arms[control].keys()==arms[test].keys(),"incorrect pair")
    result = {}
    for key in arms[control]:
        pair, runs = {}, []
        for mode in (control,test):
            order,material,calls = receipts(root,mode,key)
            pair[mode] = follow(order,material,calls,arms[mode][key])
            runs.append([{f:c.get(f) for f in ("node","device","message","seed","maximum","response","state")}
                         for c in calls])
        common = 0
        for x,y in zip(*runs):
            if x!=y:
                break
            common += 1
        result[key] = dict(identical_prefix=common,arms=pair)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path("records")/sys.argv[1])))
