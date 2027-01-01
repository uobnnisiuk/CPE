"""One scan of xs per projection. Build source as data for the existing isolated worker."""
import re
from textwrap import dedent, indent

from ..generative.formula import contained
from . import links
from .instruments import compact


def slots(order):
    return ["init", "event", *("out_"+a["name"] for a in order["api"])]


def prompt(order):
    msg = ("Supply the state and transition of ONE Python scan for all outputs as JSON strings. "
           "The system wraps your snippets inside a function and connects each output by name. "
           "init: Python statements before the scan, set up persistent state and result variables. "
           "event: Python statements inside 'for i, x in enumerate(xs):' executed once per input "
           "(i is zero-based, x the current integer). Decide when each update applies and which "
           "values survive. Use indented lines for branches. out_NAME: a single Python expression "
           "evaluated after the entire scan for API NAME, no return. "
           "Use ASCII, spaces, one statement per line, Python integers and lists. "
           "No functions, input loop, xs, imports, comments, strings or markdown. "
           "Avoid API names as variables. Use JSON escapes for newlines. Order data: ")
    return dict(format="json",text=msg+compact(order),
                schema=links.format_object({key:dict(type="string") for key in slots(order)}))


def parse(order,reply):
    model = links.read_reply(reply,slots(order))
    return model if model and all(type(x) is str for x in model.values()) else None


def render(order,model,*,finish=None,lengths=False):
    keys = slots(order)
    if type(model) is not dict or set(keys)!=model.keys():
        return None
    parts = []
    for key in (keys if finish is None else [*keys,"finish"]):
        value = model[key] if key!="finish" else finish
        if type(value) is not str or not value.strip() or len(value)>8000:
            return None
        if any(not contained(line) for line in value.split("\n") if line):
            return None
        checked = re.sub(r"\blen *\( *xs *\)", "0",value) if lengths else value
        if re.search(r"\b(return|yield|def|class|async|import|lambda|break|continue|xs|part_1)\b",checked):
            return None
        if key in ("init","event","finish"):
            parts.append(dedent(value.strip("\n")))
        elif "\n" in value:
            return None
        else:
            parts.append("("+value.strip()+")")
    tail = "" if finish is None else indent(parts.pop(),"    ")+"\n"
    init,event,*outputs = parts
    body = ("def part_1(xs):\n"+indent(init,"    ")+"\n    for i, x in enumerate(xs):\n"
            +indent(event,"        ")+"\n"+tail+"    return ("+", ".join(outputs)+",)\n")
    return project(order,body)


def project(order,body):
    """Expose the fields of an ordered result through the original interfaces."""
    for index,api in enumerate(order["api"]):
        body += f'\ndef {api["name"]}(xs):\n    return part_1(xs)[{index}]\n'
    return body
