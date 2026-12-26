"""Sealed counterfactuals. No production imports of panels or votes."""
from cpe.plant import Halt, decode, digest, require, version
from cpe.studio import instruments as io, purpose
from cpe.studio.workshop import brief
from cross_e108 import trial
from study_workshop import ordered

ROUTES = ("direct","unaided","patch","rebuild")


def intervention(raw, graph, material, calls):
    order = decode(raw)
    initial = material["attempts"][0]
    nodes = list(ordered(graph))
    estimates = {version(n):n["value"] for n in nodes
                 if n["kind"]=="distance" and n["value"]["number"]==1 and n["value"]["estimate"]}
    if not estimates:
        return None
    change = next((n["value"] for n in nodes if n["kind"]=="change"
                   and n["value"]["base"]==initial["candidate"]), None)
    ref = change["assessment"] if change else next(reversed(estimates))
    r = estimates[ref]
    base = dict(format="text",text=brief(order))
    index = 10-r["remaining"]["calls"]
    require(calls[0]["message"]==base and r["g1"]==version(order) and
            r["text"]==initial["text"] and initial["number"]==1 and
            0<index<=len(calls) and calls[index-1]["node"]=="distance", "wrong draft or goal")
    seed = calls[0]["seed"]+index
    actual = change["method"] if change else None
    if change:
        # A charged transport failure is not the response that produced this draft.
        if calls[index]["state"]=="fault":
            require(calls[index]["node"]=="revise-"+actual and calls[index]["seed"]==seed,
                    "unrelated retry")
            index += 1
            seed += 1
        call = calls[index]
        require(call["seed"]==seed and call["maximum"]==840 and call["state"]=="ok" and
                call["node"]=="revise-"+actual and version(call["message"])==change["message"]
                and call["message"]==purpose.writer(order,r,actual),"different revision")
    pair = dict(number=1,sha=digest(initial["text"].encode()),seed=seed,assessment=ref,actual=actual)
    return pair,r,base


def compare(key, raw, graph, material, events, prior, pairs, samples, inputs, produce):
    calls = [x["details"] for x in map(decode,events.splitlines()) if x["event"]=="Inference"]
    plan = intervention(raw,graph,material,calls)
    if plan is None:
        return
    pair,r,base = plan
    order = decode(raw)
    pairs[key] = pair
    inputs[key] = raw
    for route in ROUTES:
        name = key+"-"+route
        require(produce or name in prior["samples"],"missing matched revision")
        msg = base if route=="direct" else purpose.writer(order,r,route)
        sample = trial(raw,name,(msg,pair["seed"]),None if produce else prior["samples"][name],
                       record_unusable=True)
        if route=="patch":
            sample["passage"] = sample["product"]
            try:
                sample["product"] = purpose.apply(order,r,route,sample["passage"])
            except Halt as exc:
                if str(exc)!="unusable draft":
                    raise
                sample["product"] = ""
            sample["public"] = io.incident(order,sample["product"])
        samples[name] = sample
