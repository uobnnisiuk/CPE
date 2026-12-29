"""Supply result cells from the immutable API order, independent of Python exports."""
from . import links, folding
from .instruments import compact

KEYS = ("init","event","finish")


def outputs(order):
    return {"out_"+a["name"]:f"result_{i}" for i,a in enumerate(order["api"],1)}


def template(order):
    names = outputs(order)
    data = dict(order,api=[dict(a, store_in=names["out_"+a["name"]]) for a in order["api"]])
    text = ("Order data: "+compact(data)+"\n"
            "Implement this report by filling three Python blocks. For each API store the final "
            "answer in its store_in variable ("+", ".join(names.values())+
            "). Never use API names as variables. Work out what must persist and when changes take effect. "
            "The runner executes this template:\n"
            "    <init>\n    for i, x in enumerate(xs):\n        <event>\n    <finish>\n"
            "init sets up state ONCE, including empty input. event handles ONE current integer x at "
            "zero-based position i. finish runs once after all events (use pass if nothing to do). "
            )
    return text


def prompt(order):
    text = (template(order)+"Respond as JSON. Each value is just the Python statements inside the block, "
            "without outer indentation. Indent nested code with spaces. Use integers and lists. "
            "No def, return, xs, strings, comments or semicolons. Use escaped newlines.")
    return dict(format="json",text=text.replace("<|","< |"),
                schema=links.format_object({k:dict(type="string") for k in KEYS}))


def parse(order,reply):
    data = links.read_reply(reply,KEYS)
    return data if data and all(type(v) is str for v in data.values()) else None


def render(order,model,*,lengths=True):
    if type(model) is not dict or set(model)!=set(KEYS):
        return None
    # Both boundaries of the generated loop are controlled by the host.
    blocks = {}
    for key in KEYS:
        value = model[key]
        if type(value) is not str or not value.strip() or len(value)>8000:
            return None
        lines = []
        for line in value.split("\n"):
            code = line.partition("#")[0].rstrip().removesuffix(";")
            if code.strip():
                lines.append(code)
        blocks[key] = "\n".join(lines)
    return folding.render(order,dict(init=blocks["init"],event=blocks["event"],**outputs(order)),
                          finish=blocks["finish"],lengths=lengths)
