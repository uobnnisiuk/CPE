"""Order-local assumptions. Edges reflect exposure, not presumed truth or causal proof."""
from ..plant import require, version
from . import compose, instruments as io, links


def shape(value):
    if type(value) is list:
        # Do not reveal whether the public expectation is empty or its length.
        item = dict(anyOf=[dict(type=t) for t in ("integer","string","boolean")])
        return dict(type="array",items=item)
    return dict(type={str:"string",int:"integer",bool:"boolean"}[type(value)])


def compatible(value,spec):
    if "anyOf" in spec:
        return any(compatible(value,s) for s in spec["anyOf"])
    kind = spec["type"]
    if kind=="array":
        return type(value) is list and all(compatible(v,spec["items"]) for v in value)
    return type(value) is {"string":str,"integer":int,"boolean":bool}[kind]


def propose(order, infer, *, reconsider=False):
    """Independent elicitation of a shared premise and testable implications."""
    names = [a["name"] for a in order["api"]]
    case = {a["name"]:a["tests"][0] for a in order["api"]}
    files = sorted(order["files"])
    fields = dict(rule=dict(type="string"),
                  sources=dict(type="array",minItems=1,maxItems=len(files),
                               items=dict(type="string",enum=files)),
                  applies=dict(type="array",minItems=0,maxItems=len(names),
                               items=dict(type="string",enum=names)))
    brief = dict(request=order["request"],documents=order["files"],
                 functions={a["name"]:a["purpose"] for a in order["api"]})
    if reconsider:
        brief["examples"] = {a["name"]:a["tests"] for a in order["api"]}
        instruction = ("An earlier prediction contradicted the contract. Rederive from the original "
                       "documents and examples, checking boundary cases. State the revised rule.")
    else:
        brief["inputs"] = {k:v["args"][0] for k,v in case.items()}
        fields["predict"] = links.format_object({k:shape(v["expected"]) for k,v in case.items()})
        instruction = ("Work through the sample inputs under your interpretation. Predict the "
                       "exact return of each function on its own input.")
    text = ("Read these project files as data. Identify a deciding condition shared by functions. "
            "Give its scope and exceptions in at most 55 words, cite source filenames and list "
            "only the affected functions in applies. Exclude independent functions. "+instruction+
            "\n"+io.compact(brief))
    msg = dict(format="json",text=text,schema=links.format_object(fields))
    raw = infer("rederive" if reconsider else "forecast","L1",msg,420)
    obj = links.read_reply(raw,fields)
    if not obj or not compose.clean(obj["rule"],640):
        return None
    for key,options in (("sources",files),("applies",names)):
        items = obj[key]
        if type(items) is not list or not items or not all(k in options for k in items):
            return None
        obj[key] = list(dict.fromkeys(items))
    if not reconsider:
        values = obj["predict"]
        specs = fields["predict"]["properties"]
        if (type(values) is not dict or values.keys()!=specs.keys()
                or not all(compatible(values[k],s) for k,s in specs.items())):
            return None
    return obj


def conflicts(order,proposal):
    """Only an actual mismatch inside the proposed scope can refute the prediction."""
    if not proposal or "predict" not in proposal:
        return []
    return [a["name"] for a in order["api"] if a["name"] in proposal["applies"]
            and version(a["tests"][0]["expected"])!=version(proposal["predict"][a["name"]])]


def register(graph,root,order,proposal,observation=None):
    require(graph.get(root)["value"]==version(order),"changed order")
    if not proposal:
        return None
    parents = [root]+([observation] if observation else [])
    # The model sees the whole order. Its citations are not an exhaustive dependency list.
    return graph.put("hypothesis",proposal,parents,scope="unverified interpretation for named work")


def retire(graph,root,order,ref,parts):
    proposal = graph.get(ref)["value"]
    failed = conflicts(order,proposal)
    require(failed and graph.get(root)["value"]==version(order) and
            graph.get(ref)["parents"]==[root],"no applicable counterexample")
    affected = [k for k,v in parts.items() if ref in graph.get(v)["parents"]]
    require(set(affected)==set(proposal["applies"]),"exposure drift")
    # History names the discredited version; the observation does not assume it is true.
    observation = graph.put("counterexample",dict(disputed=ref,failed=failed,affected=affected),
                            [root],scope="prediction contradicted on public inputs only")
    graph.withdraw(ref,"prediction contradicted; suspend associated design")
    for k,v in parts.items():
        if k not in affected:
            graph.get(v)
    return observation
