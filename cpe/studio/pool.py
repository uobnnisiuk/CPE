"""Bind the order's list outputs to the scan. Compose only complete public groups."""
from textwrap import dedent
from . import folding, interventions, links
from .instruments import compact

KEYS = ("init","event")


def template(order):
    data = dict(order,api=[dict(a,output=a["name"]+"_list") for a in order["api"]])
    return ("Order data: "+compact(data)+"\n"
            "Write two Python blocks. init runs once before the input. event runs once for "
            "each integer x in input order with zero-based index i. Design the state and "
            "update it at the correct time. The runner creates empty result lists "+
            ", ".join(a["output"] for a in data["api"])+
            " before init and returns them after all events. Use .append on the specified "
            "list when that API should report an integer at this event. Never use API names "
            "as variables. No outer loop, xs, functions, return, strings or comments. ")


def prompt(order):
    msg = template(order)+("Return JSON. Each block is an array of Python lines, one statement "
                           "per string. Indent nested code with four spaces inside the strings. "
                           "No semicolons.")
    return dict(format="json",text=msg.replace("<|","< |"),schema=links.format_object(
        {k:dict(type="array",items=dict(type="string"),minItems=1) for k in KEYS}))


def parse(order,reply):
    groups = links.read_reply(reply,KEYS)
    if not groups or any(type(g) is not list or not g or
                         any(type(line) is not str or "\n" in line for line in g) for g in groups.values()):
        return None
    return {k:"\n".join(g) for k,g in groups.items()}


def render(order,model):
    if type(model) is not dict or set(model)!=set(KEYS) or any(type(v) is not str for v in model.values()):
        return None
    # Prevent an export name from also naming another API's result cell.
    names = [a["name"] for a in order["api"]]
    outputs = {"out_"+name:name+"_list" for name in names}
    if set(names).intersection(outputs.values()) or not model["init"].strip():
        return None
    init = "".join(var+" = []\n" for var in outputs.values())+dedent(model["init"])
    return folding.render(order,dict(init=init,event=model["event"],**outputs))


def complete(draft):
    groups = {}
    for test in draft["trace"]["conditions"]:
        groups.setdefault(test["name"],[]).append(test["result"]=="passed")
    return {name for name,results in groups.items() if all(results)}


def combine(order,base,donor):
    """The donor scan and the retained definitions must have disjoint dependencies."""
    names = {a["name"] for a in order["api"]}
    kept = complete(base)
    need = names-kept
    if not kept or not need or not need<=complete(donor) or not base["units"]:
        return None
    layout = donor["trace"]["calls"]
    if ("part_1" in base["units"] or "part_1" not in layout or layout["part_1"]["uses"]
            or any(layout[k]["uses"]!=["part_1"] for k in need)
            or any(need.intersection(span["uses"]) for span in base["trace"]["calls"].values())):
        return None
    return interventions.transfer(order,base,donor,need|{"part_1"})
