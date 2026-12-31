"""Bind the E243 changes of activity, prompt and scope to earlier public work."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching, conditions, construct, pool, reframe, workshop
from cpe.studio.comparison import FACTORIAL, SELECTED
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


def inspect(order,book,calls,row,style):
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    completed,work,steps = 0,[],[]
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="retention":
            completed += 1
        if kind not in ("viewpoint","synthesis"):
            continue
        i = v["active"]
        active = drafts[i-1]
        require(completed and i==drafts[completed-1]["selected"] and
                active["decision"] in node["parents"],"unknown point of use")
        if kind=="synthesis":
            from cpe.studio.composition import confirmed
            supplier = v["edit"]["provider"]
            target = v["edit"]["target"]
            edit,body = confirmed(order,active,target)
            actual = drafts[completed]
            ordered_base = dict(active,units=branching.files(active["text"],active["trace"]["calls"]))
            require(edit==v["edit"] and actual["plan"]["route"]=="synthesis"
                    and active["sources"][supplier] in node["parents"]
                    and (not actual["units"] or actual["sources"].get(supplier)==active["sources"][supplier])
                    and version(node) in graph.get(actual["candidate"])["parents"]
                    and v["product"]==version(actual["text"])
                    and actual["text"]==workshop.combine(ordered_base,target,body).strip()+"\n",
                    "unbound control synthesis")
            steps.append(dict(v,selected=actual["selected"]))
            continue
        slot = v["slot"]
        call = calls[slot-1]
        task = construct.frontier(order,active)
        plan = reframe.next_work(order,active,task,drafts[:completed],v["ordinary"],style)
        target = plan["target"]
        require(slot>1 and call["node"]=="retry" and all(
            1<=n<=completed and drafts[n-1]["decision"] in node["parents"] for n in v["sources"]),
            "unbound observation")
        request = branching.instructions(order,plan=dict(route="local",target=target) if target else None)
        if target:
            request.update(start="def "+target+"(xs):\n")
            request["text"] += "\nOnly the function body remains to be completed. No other definitions."
        actual = request
        if target and style in ("tuned","combined"):
            actual = conditions.apply(request,active,target,SELECTED)
        label = SELECTED if request!=actual else "plain"
        actual["text"] = actual["text"].replace("<|","< |")
        require(dict(plan,slot=slot,message=version(actual),condition=label)==v
                and actual==call["message"] and slot==len(work)+2,"misattributed prompt")
        result = row["slots"][slot-1]
        proposed = result["proposals"]
        d = drafts[proposed[0]-1] if proposed else None
        uses = d and d["trace"]["calls"].get(target)
        available = sorted(set(task[2]) & pool.complete(active)) if task else []
        work.append(dict(v,base=version(active["text"]),available=available,
                         used=sorted(set(uses["uses"]) & set(available)) if uses else None,
                         issued=proposed,selected=result["selected"],after_trial=completed,
                         gain=result.get("public_delta"),independent_delta=result.get("independent_delta")))
    require(completed==len(drafts) and len(work)==len(calls)-1 and
            len(steps)==sum(d["plan"]["route"]=="synthesis" for d in drafts),"missing evidence")
    return dict(work=work,steps=steps)


def study(root):
    require(SELECTED==decode(read(root.parent/"e242"/"trials.json"))["test_condition"],"condition changed")
    data = decode(read(root/"production.json"))
    results = {}
    for key,job in data["orders"].items():
        arms = results[key] = {}
        for style in FACTORIAL:
            for b in "ab":
                mode = "base"+style+b
                order,book,calls = receipts(root,mode,key)
                row = job["arms"][mode]
                arms[mode] = inspect(order,book,calls,row,style)
                control = "base"+("pivotwork" if style=="combined" else "reclaim")+b
                other = job["arms"][control]["slots"]
                for act in arms[mode]["work"]:
                    i = act["slot"]-1
                    shared = (i<len(other) and other[i]["requested"]==(act["target"] or "all")
                              and other[i]["seed"]==row["slots"][i]["seed"]
                              and other[i-1]["product"]==act["base"])
                    act.update(control=control,matched=shared)
                    if shared:
                        act.update(same_reply=other[i]["reply"]==row["slots"][i]["reply"],
                                   control_independent=other[i]["independent"],
                                   after_independent=row["slots"][i]["independent"])
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
