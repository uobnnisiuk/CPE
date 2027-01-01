"""One scan of xs per projection. Build source as data for the existing isolated worker."""
import ast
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


def project(order,body,*,lists=()):
    """Expose the fields of an ordered result through the original interfaces."""
    for index,api in enumerate(order["api"]):
        value = f"part_1(xs)[{index}]"
        if index in lists:
            value = f"list({value})"
        body += f'\ndef {api["name"]}(xs):\n    return {value}\n'
    return body


def delivery(order,body,draft):
    """One provisional change at a known receiver. No execution or value inference."""
    from ..plant import version
    from .salvage import observed
    api = order["api"]
    if (len(api)!=2 or not observed(draft) or draft["text"]!=project(order,body)
            or draft["screen"]["verdict"]!="Fail"):
        return
    # A narrow literal contract in G1, corroborated by all declared examples.
    # We do not infer an output contract just from a few examples.
    clause = re.search(r"(?:^|(?<=\. ))(?:Both functions return|Both reports are|Return) "
                       r"lists of (integers|strings)\.(?= |$)",order["request"])
    if not clause:
        return
    scalar = int if clause[1]=="integers" else str
    if not all(type(t["expected"]) is list and all(type(v) is scalar for v in t["expected"])
               for a in api for t in a["tests"]):
        return
    # Require a single final pair on every normal return. The isolated
    # contract has already rejected nested definitions and dynamic calls.
    try:
        module = ast.parse(body)
    except (ValueError,SyntaxError,OverflowError,RecursionError):
        return
    if len(module.body)!=1 or not isinstance(module.body[0],ast.FunctionDef):
        return
    fn = module.body[0]
    returns = [n for n in ast.walk(fn) if isinstance(n,ast.Return)]
    if (fn.name!="part_1" or returns!=[fn.body[-1]] or
            not isinstance(returns[0].value,(ast.Tuple,ast.List)) or len(returns[0].value.elts)!=2
            or any(isinstance(n,ast.Name) and n.id=="tuple" and isinstance(n.ctx,ast.Store)
                   for n in ast.walk(fn))):
        return
    fields = []
    for i,expr in enumerate(returns[0].value.elts):
        if not (isinstance(expr,ast.Call) and isinstance(expr.func,ast.Name)
                and expr.func.id=="tuple" and len(expr.args)==1 and not expr.keywords):
            continue
        tests = [t for t in draft["trace"]["conditions"] if t["name"]==api[i]["name"]]
        if (len(tests)==len(api[i]["tests"]) and tests and
                all(t["result"].endswith(" actual=tuple") for t in tests)):
            fields.append(i)
    if not fields:
        return
    result = project(order,body,lists=fields)
    if len(result.encode())<=16000:
        return dict(kind="ordered fields",declaration=clause[0],body=version(body),
                    fields=fields,original=version(draft["text"])),result
