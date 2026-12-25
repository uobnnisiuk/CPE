"""After measured failure, discover a possible working reference outside the failed set."""
from ..plant import require, version
from . import compose, instruments as io, links


def shapes(entry):
    return {type(x).__name__ for case in entry["tests"] for x in case["args"][0]}


def candidates(order,failed,passed):
    kind = shapes(failed)
    return [entry for entry in order["api"] if entry["name"] in passed
            and kind and shapes(entry)==kind]


def interpret(order,entry,error,options,infer):
    names = [e["name"] for e in options]
    fields = dict(reason=dict(type="string"),reference=dict(type="string",enum=names+["-"]),
                  difference=dict(type="string"),algorithm=dict(type="string"))
    text = ("Reconstruct the requirements from the source files. Explain the discrepancy between "
            "expected and actual on this failed interface. Which, if any, working interface "
            "shares an underlying rule with it? Use - for none. Distinguish exactly what can "
            "transfer and what must differ. Derive a corrected algorithm, tracing it against "
            "the example. Be specific. Under 160 words total. Project data:\n"+
            io.compact(dict(request=order["request"],files=order["files"],failed=entry,
                            diagnostic=error,working=options)))
    msg = dict(format="json",schema=links.format_object(fields),text=text)
    obj = links.read_reply(infer("diagnose","L1",msg,380),fields)
    if (not obj or obj["reference"] not in names+["-"] or
            not all(compose.clean(t,900) for t in obj.values())):
        return None
    return obj


def rediscover(order,root,graph,row,failed,infer,dispatch):
    require(graph.get(root)["value"]==version(order),"order mismatch")
    entries = {a["name"]:a for a in order["api"]}
    checks = {name:graph.get(ref) for name,ref in row["checks"].items()}
    require(set(checks)==set(entries) and all(t["parents"]==[row["parts"][k]]
            and t["kind"]=="unit_test" for k,t in checks.items()),"test binding")
    passed = {k for k,t in checks.items() if t["value"]["verdict"]=="Pass"}
    plans = {}
    for name in failed:
        verdict = checks[name]["value"]
        if verdict["verdict"]!="Fail":
            continue
        diagnostic = verdict["errors"][:1]
        old = row["parts"][name]
        def suspend():
            marker = graph.put("counterexample",dict(name=name,version=old,error=diagnostic),
                               [root],scope="reject this implementation only")
            graph.withdraw(old,"public behavior contradicts the contract")
            return marker
        marker = dispatch("withdraw","L3",suspend,[old,row["checks"][name]])
        options = candidates(order,entries[name],passed)
        obj = interpret(order,entries[name],diagnostic,options,infer)
        context = dict(contradiction=diagnostic,proposal=obj)
        # Selection saw which interfaces passed. Record that dependency even if none was used.
        parents = [marker]+[row["checks"][a["name"]] for a in options]
        if obj and obj["reference"]!="-":
            key = obj["reference"]
            sample = graph.get(row["parts"][key])["value"]
            require(sample["name"]==key,"unrelated code")
            context.update(example=dict(public_only=key,source=sample["text"]))
        plans[name] = dispatch("commission","L3",lambda:graph.put(
            "relation",context,parents,scope="possible analogy only; no calls or proof"),
            [name,parents,context])
    return plans
