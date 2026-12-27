"""Offline after sealing. A changed conjunction is not proof of relevance to G1."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, factors, finite, construct, workshop, links
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_outcome import receipts
from study_workshop import ordered


def relations(data):
    graph = Lineage(**data["trial_graph"])
    graph.check()
    attempts = []
    latest = {}
    for node in ordered(graph):
        item = node["value"]
        if node["kind"]=="relation-unit":
            index = item["index"]
            require(item["replaces"]==latest.get(index),"wrong predecessor")
            latest[index] = version(node)
        if node["kind"]!="sweep":
            continue
        p = graph.get(item["predicate"])["value"]
        grid = graph.get(p["domain"])["value"]["axes"]
        if "units" not in p:
            attempts.append(dict(independent=version(p["source"]),ok=item["result"]["ok"]))
            continue
        units = [graph.get(k)["value"] for k in p["units"]]
        indices = [u["index"] for u in units]
        plan = graph.get(units[0]["partition"])["value"]
        total = len(plan["groups"])
        require(plan["domain"]==p["domain"]==item["domain"] and
                [latest[i] for i in indices]==p["units"] and
                (len(indices)==1 or indices==list(range(total))),"wrong unit coverage")
        parts = {u["index"]:u["source"] for u in units}
        source = factors.join(parts)
        require(source==p["source"],"changed join")
        observation = item["result"]
        entry = dict(units=p["units"],indices=indices,complete=len(indices)==total,
                     ok=observation["ok"],revised=[bool(u["replaces"]) for u in units])
        attempts.append(entry)
        if not observation["ok"]:
            continue
        value = observation["value"]
        entry.update(matches=value["matched"],visits=value["visited"])
        if not entry["complete"]:
            continue
        effects = {}
        for i in indices:
            rest = {k:v for k,v in parts.items() if k!=i}
            if not rest:
                count = value["visited"]
            else:
                probe = finite.sweep(factors.join(rest),grid)
                count = probe["value"]["matched"] if probe["ok"] else None
            if count is not None:
                require(count>=value["matched"],"unexpected interaction after removal")
            effects[i] = None if count is None else count-value["matched"]
        entry["extra_if_omitted"] = {str(i):e for i,e in effects.items()}
    return attempts


def edits(order,data,calls):
    graph = Lineage(**data["trial_graph"])
    graph.check()
    attempts = {d["candidate"]:d for d in data["attempts"]}
    events = []
    active = None
    for node in ordered(graph):
        v = node["value"]
        if node["kind"]=="retention":
            active = data["attempts"][v["selected"]-1]
        if node["kind"]!="splice":
            continue
        base = attempts[v["base"]]
        name = v["unit"]
        require(base is active and base["sources"][name]==v["prior"],"stale unit")
        unit = base["units"][name]
        scope = graph.get(node["parents"][0])["value"]
        msg = construct.repair(order,base,name)
        require(msg and scope["message"]==version(msg) and scope["unit"]==name and
                scope["base"]==v["base"],"repair outside scope")
        replies = [c["response"]["text"] for c in calls if c.get("state")=="ok" and version(c["message"])==scope["message"]
                   and version(c["response"]["text"])==scope["response"]]
        require(replies and links.read_reply(replies[0],msg["schema"]["properties"])==v["change"],
                "unbound edit")
        source = construct.splice(unit,v["change"])
        require(version(source)==v["result"],"different edit")
        entry = dict(unit=name,base=base["number"],applied=False)
        events.append(entry)
        proposals = [d for k,d in attempts.items() if version(node) in graph.get(k)["parents"]]
        if not proposals:
            require(any(n["kind"]=="discard" and version(node) in n["parents"]
                        for n in graph.nodes.values()),"unaccounted edit")
            continue
        new, = proposals
        # Canonical JSON sorts keys. Recover actual definition order from the parsed spans.
        ordered_units = branching.files(base["text"],base["trace"]["calls"])
        require(ordered_units==base["units"],"changed source spans")
        original = dict(base,units=ordered_units)
        product = content(workshop.combine(original,name,content(source,order)),order)
        require(new["text"]==product and new["base"]==base["number"],"wrong base or edit")
        entry.update(proposed=new["number"],applied=new["number"]==new["selected"],
                     first=v["change"]["first"],last=v["change"]["last"],
                     body_lines=len(unit.splitlines())-1,added=new["added"],lost=new["lost"],
                     preserved=sorted(set(base["trace"]["passed"]) & set(new["trace"]["passed"])))
    return events


def study(era):
    root = Path("records")/era
    if era=="e157":
        results = {}
        for mode,keys in decode(read(root/"results.json"))["arms"].items():
            output = results[mode] = {}
            for key in keys:
                order,data,calls = receipts(root,mode,key)
                if not data:
                    output[key] = None
                    continue
                plan = next((node["value"] for node in ordered(Lineage(**data["trial_graph"]))
                             if node["kind"]=="partition"),None)
                evidence = None
                if plan and (plan.get("common") or plan.get("frame")):
                    from cpe.studio.instruments import compact
                    evidence = compact({k:plan[k] for k in ("common","frame")})
                output[key] = dict(partition=plan,received=[
                    bool(evidence and evidence in call["message"]["text"])
                    for call in calls if call["node"]=="relation"],sweeps=relations(data))
        return results
    arm = {"e152":"factor","e153":"keepunit"}[era]
    output = {}
    for key in decode(read(root/"results.json"))["arms"][arm]:
        order,data,calls = receipts(root,arm,key)
        output[key] = None if not data else (relations(data) if era=="e152" else edits(order,data,calls))
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1])))
