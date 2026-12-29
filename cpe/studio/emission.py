"""For orders whose public contract is zero or one integer per event per API."""
import re
from textwrap import dedent

from . import folding, links
from .instruments import compact

KEYS = ("init","event")


def template(order):
    data = dict(order,api=[dict(a,emit_by_assigning=f"send_{i}")
                           for i,a in enumerate(order["api"],1)])
    return ("Order data: "+compact(data)+"\n"
            "Fill two Python blocks. The runner executes init ONCE before the input, then "
            "event once for each integer x at zero-based position i, in order. "
            "Design the state to remember and update. Each event starts with "+
            ", ".join(f"send_{i}" for i in range(1,len(order["api"])+1))+
            " reset to None. For each API, assign its send variable ONE integer for this event, "
            "or leave it None to omit that event for this API. The runner collects the integers "
            "in order and returns a list for each API. Do not store output lists yourself. "
            "Never use API names as variables. Use integer and boolean state, lists if needed. "
            "No functions, return, xs, comments, strings or semicolons. "
            "Write Python statements with spaces for indentation and escaped newlines. ")


def prompt(order):
    return dict(format="json",text=(template(order)+"Return JSON.").replace("<|","< |"),
                schema=links.format_object({k:dict(type="string") for k in KEYS}))


def parse(order,reply):
    data = links.read_reply(reply,KEYS)
    return data if data and all(type(v) is str for v in data.values()) else None


def render(order,model):
    if type(model) is not dict or set(model)!=set(KEYS):
        return None
    # Never allow a fragment to address the output buffers or alter the wrapper.
    if any(type(v) is not str or not v.strip() or len(v)>8000 or
           re.search(r"\bstream_[0-9]+\b",v) for v in model.values()):
        return None
    def clean(source):
        lines = (line.partition("#")[0].rstrip().removesuffix(";") for line in source.split("\n"))
        return dedent("\n".join(line for line in lines if line.strip()))
    init,event = clean(model["init"]),clean(model["event"])
    if not init or not event:
        return None
    setup,reset,collect,outputs = [],[],[],{}
    for i,api in enumerate(order["api"],1):
        setup.append(f"stream_{i} = []")
        reset.append(f"send_{i} = None")
        collect.append(f"if send_{i} is not None:\n    stream_{i}.append(send_{i})")
        outputs["out_"+api["name"]] = f"stream_{i}"
    return folding.render(order,dict(init="\n".join([*setup,init]),
                                     event="\n".join([*reset,event,*collect]),**outputs))
