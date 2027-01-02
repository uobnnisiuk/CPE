"""Post-seal audit. Follow a particular commissioned body to the linked version."""
from pathlib import Path
import sys

from cpe.plant import Halt,decode,digest,encode,read,require,version
from cpe.studio import branching,components,instruments,runtime
from cpe.studio.comparison import BRIEFING
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_outcome import receipts
from study_workshop import ordered


def tracked(root,mode,key,bank=None):
    order,book,calls = receipts(root,mode,key)
    _,style,start = runtime.OPERATING[mode]
    installation = runtime.adapter(mode)
    if not book:
        return dict(unavailable=True,roles=[])
    graph = Lineage(**book["trial_graph"])
    graph.check()
    rows = list(ordered(graph))
    specs = [n for n in rows if n["kind"]=="duty-spec"]
    checked = [n for n in rows if n["kind"]=="duty-result"]
    require(len(specs)==len(checked)<=4,"duty count")
    require(len(specs)==sum(c["node"]=="piece" and c["state"]=="ok" for c in calls),
            "unaccounted receipt")
    trials = book["attempts"]
    api = {a["name"]:a for a in order["api"]}
    retained,previous,logs = {},{},[]
    carries = [n for n in rows if n["kind"]=="duty-carry"]
    for node in carries:
        v = node["value"]
        k = v["target"]
        d = trials[v["step"]-1]
        observed = branching.trace(order,instruments.incident(order,d["text"]))
        subset = [r for r in observed["conditions"] if r["name"]==k]
        local = list(range(1,len(api[k]["tests"])+1))
        body = branching.files(d["text"],observed["calls"])[k]
        require(len(carries)==1 and style=="remainder" and v["order"]==version(order)
                and d["plan"]["route"] in ("reclaim","exposure") and d["selected"]!=v["step"]
                and d["decision"] in node["parents"] and d["sources"][k] in node["parents"]
                and graph.get(d["sources"][k])["value"]==dict(name=k,text=body)
                and not observed["calls"][k]["uses"] and observed==d["trace"]
                and all(t["result"]!="unobserved" for t in observed["conditions"])
                and [r["id"] for r in subset]==v["public"] and [r["case"] for r in subset]==local
                and all(r["result"]=="passed" for r in subset)
                and all(s["value"]["slot"]>d["calls"] for s in specs),"unsupported omission")
        retained[k] = dict(body=body,ref=version(node),passed=local,slot=d["calls"])
    for spec,verdict in zip(specs,checked,strict=True):
        info,r = spec["value"],verdict["value"]
        k,i = info["target"],info["slot"]
        a = api[k]
        c = calls[i-1]
        expected = BRIEFING if k in previous and style!="unitfirst" else ""
        require(info["order"]==version(order) and info["previous"]==previous.get(k)
                and info["position"]==expected and c["message"]==info["instructions"]
                ==components.commission(order,k,expected) and c["node"]=="piece"
                and c["seed"]==start+i-1 and c["device"]==installation.profile["id"]
                and c["response"]["prompt"]==version(installation.prompt(c["message"]))
                and c["maximum"]==900 and c["state"]=="ok","assignment")
        raw = c["message"]["start"]+c["response"]["text"]
        source = graph.get(r["source"])
        require(r["source"] in verdict["parents"] and version(spec) in source["parents"]
                and source["value"]==dict(target=k,slot=i,source=raw)
                and r["target"]==k and r["slot"]==i,"provenance")
        view = dict(order,api=[a])
        try:
            body = content(raw,view)
        except Halt as exc:
            require(str(exc)=="unusable draft","unexpected refusal")
            body = None
        passes = None
        if body:
            check = instruments.incident(view,body)
            require(check==r["screen"],"piece replay")
            obs = branching.trace(view,check)
            if set(obs["calls"])=={k} and all(t["result"]!="unobserved" for t in obs["conditions"]):
                passes = obs["passed"]
        else:
            require(r["screen"] is None,"executed unusable input")
        before = retained.get(k)
        require(before is None or len(before["passed"])<len(a["tests"]),"repurchased complete role")
        improved = passes is not None and (before is None or set(passes)>set(before["passed"]))
        require(r["passed"]==passes and r["retained"]==improved,"retention")
        previous[k] = version(verdict)
        if improved:
            retained[k] = dict(body=body,ref=previous[k],passed=passes,slot=i)
        log = dict(target=k,slot=i,seed=c["seed"],position=expected or "plain",
                   message=version(c["message"]),body=digest(body.encode()) if body else None,
                   public=passes,complete=passes is not None and len(passes)==len(a["tests"]),
                   kept=improved,input=c["response"]["input"],output=c["response"]["output"],
                   elapsed_ns=c["elapsed_ns"])
        if bank is not None:
            from study_movement153 import outcomes
            ok = outcomes(view,body,bank) if passes is not None else None
            log.update(independent=None if ok is None else len(ok))
        logs.append(log)
    result = dict(roles=logs,linked=None,retained={k:v["slot"] for k,v in retained.items()})
    assemblies = [n for n in rows if n["kind"]=="duty-assembly"]
    require(len(assemblies)<=1,"unbounded integration")
    for node in assemblies:
        require(retained.keys()==api.keys(),"incomplete assembly")
        refs = {k:retained[k]["ref"] for k in api}
        text = "\n".join(retained[k]["body"] for k in api)
        require(set(refs.values())<=set(node["parents"]) and
                node["value"]==dict(route="assemble",parts=refs,product=version(text)),
                "different installation")
        linked, = [d for d in trials if d["plan"]["route"]=="assemble"]
        require(linked["text"]==text and version(node) in graph.get(linked["candidate"])["parents"],
                "different product")
        final = trials[trials[-1]["selected"]-1]
        final_units = final["units"]
        same = [k for k in api if linked["units"].get(k) and
                linked["units"][k]==final_units.get(k)]
        result["linked"] = dict(number=linked["number"],public=linked["trace"]["passed"],
                               product=digest(text.encode()),unchanged=same)
    return result


def audit(root,exam=None):
    results = decode(read(root/"results.json"))
    if exam:
        from studio_evidence import snapshot
        cases = snapshot(exam,results["criteria"])
    return {mode:{k:tracked(root,mode,k,decode(cases[k+".exam.json"]) if exam else None)
                  for k in jobs} for mode,jobs in results["arms"].items()}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(audit(*map(Path,sys.argv[1:]))))
