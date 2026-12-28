"""E179 sealed runs. Trace implementation, problem representation, solver and product separately."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio.design import read_design
from cpe.studio.lineage import Lineage
from cpe.studio.operating import condition
from study_capacity179 import GROUPS, MODES, SEEDS
from study_outcome import receipts
from study_workshop import ordered


def trace(order, data, calls, style):
    steps = []
    for call in calls:
        role = call["node"]
        if role not in ("roles", "constraints"):
            continue
        msg = call["message"]
        prefix = condition(style,role,{"text":""})["text"]
        require(msg["text"].startswith(prefix), "missing operating instruction")
        body = dict(msg, text=msg["text"][len(prefix):])
        response = call.get("response",{})
        steps.append(dict(node=role,input=response.get("input"),instruction_chars=len(prefix),
                          body=version(body),message=version(msg),seed=call["seed"],
                          response=version(response["text"]) if "text" in response else None))
    if not data:
        return dict(steps=steps,observed=False)
    graph = Lineage(**data["trial_graph"])
    graph.check()
    translations, queries, installs = [], [], []
    retry = []
    for node in ordered(graph):
        kind, value = node["kind"], node["value"]
        if kind=="interpretation":
            require(value["order"]==version(order), "wrong order")
            notes = value["notes"]
            translations.append(dict(route=notes and notes["route"],notes=version(notes) if notes else None))
        if kind in ("undecided","equipment-stop","equipment-result"):
            retry.append((kind,value))
        if kind in ("formulation","binding"):
            result = value["result"]
            require(all(r["source"]==value["source"] for _,r in retry),"changed on retry")
            if any(k=="equipment-stop" for k,_ in retry):
                require(retry[-1]==("equipment-result",dict(source=value["source"],result=result)),
                        "missing solver response")
            q = dict(kind=kind,source=version(value["source"]),status=result["status"],
                     prior=[r["result"]["status"] for k,r in retry if k!="equipment-result"],
                     simple=any(k=="undecided" for k,_ in retry),
                     recovery=any(k=="equipment-result" for k,_ in retry))
            if kind=="formulation":
                require(value["request"]==version(order) and any(
                    s["message"]==value["message"] and s["response"]==value["response"]
                    for s in steps if s["node"]=="constraints"), "formula detached from generation")
                if result["status"]=="sat":
                    q["witness_final"] = read_design(order,data["current"])==result["model"]
            else:
                q["bound_trial"] = value["number"]
            queries.append(q)
            retry.clear()
        if kind=="installation":
            installs.append(dict(changed=value["changed"],adopted=value["proposal"]==value["active"]))
    require(not retry,"orphan equipment retry")
    return dict(steps=steps,observed=True,translations=translations,queries=queries,
                installations=installs,stop=data["stop"],changed=data["first"]!=data["current"])


def contrast(a,b):
    def first(row, node):
        return next((s for s in row["steps"] if s["node"]==node),None)

    def equal(node,field):
        steps = [first(row,node) for row in (a,b)]
        if not all(steps) or any(s[field] is None for s in steps):
            return None
        return steps[0][field]==steps[1][field]

    return dict(same_roles=equal("roles","message"),same_notes_response=equal("roles","response"),
                same_initial_body=equal("constraints","body"),
                same_initial_formula_response=equal("constraints","response"))


def study(root):
    records = decode(read(root/"results.json"))["arms"]
    require(records.keys()==set(MODES),"missing arms")
    orders, groups = {}, {}
    for mode in MODES:
        group = mode[:-1]
        counts = groups.setdefault(group,Counter())
        for key in sorted(records[mode]):
            row = trace(*receipts(root,mode,key),GROUPS[group][1])
            orders.setdefault(key,{})[mode] = row
            counts["runs"] += 1
            if not row["observed"]:
                counts["unobserved"] += 1
                continue
            counts["changed"] += int(row["changed"])
            counts.update(q["kind"]+"_"+q["status"] for q in row["queries"])
            counts["switch_simple"] += sum(q["simple"] for q in row["queries"])
            counts["recovery_attempts"] += sum(q["recovery"] for q in row["queries"])
            counts["recovered_decisions"] += sum(q["recovery"] and q["status"] in ("sat","unsat")
                                                 for q in row["queries"])
    pairs = {str(seed):{key:contrast(o["basetrait"+s],o["basephase"+s]) for key,o in orders.items()}
             for s,seed in SEEDS.items()}
    return dict(orders=orders,groups=groups,fixed_vs_phase=pairs)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
