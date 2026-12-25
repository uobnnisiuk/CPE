"""Attach a proposed interpretation to a measured dependency slice, not a return position."""
import ast
import math

from ..plant import require, version
from . import compose, instruments as io, links, session
from .work import content


def identify(order, target, program, report, infer):
    """The mapper sees the definitions, not the forecast, observed values, or previous answers."""
    require(report["contract"]==version(order) and report["artifact"]==version(program),"stale measure")
    if report["status"]!="recorded":
        return None
    statements = ast.parse(program).body[0].body[:-1]  # only amend.formula output
    expressions = {s.targets[0].id: s.value for s in statements}
    require(expressions.keys()==report["payload"].keys(),"missing row")
    choices = [k for k,v in expressions.items() if any(isinstance(n,ast.BinOp) for n in ast.walk(v))]
    if not choices:
        return None
    # Use an dash as abstention, distinct from all legal variable names.
    schema = dict(why=dict(type="string"),field=dict(type="string",enum=choices+["-"]))
    text = (io.compact(order)+"\nTarget and unit: "+io.compact(target)+
            "\nProposed calculations:\n"+program+
            "\nWhich computed variable measures exactly that target in that unit? "
            "Inspect the formula and original data. Explain the match or mismatch in at most "
            "35 words. Use a dash if none. Ignore unrelated calculations.")
    msg = dict(format="json",schema=links.format_object(schema),text=text)
    obj = links.read_reply(infer("identify","L1",msg,164),schema)
    if not obj or obj["field"] not in choices or not compose.clean(obj["why"],380):
        return None
    key = obj["field"]
    if not -1e20<report["payload"][key]<1e20:
        return None
    # Formula compiler admits references to earlier expressions only.
    needed = {key}
    for k,v in reversed(list(expressions.items())):
        if k in needed:
            needed.update(n.id for n in ast.walk(v) if isinstance(n,ast.Name))
    trace = [dict(name=k,expression=ast.unparse(v),value=report["payload"][k])
             for k,v in expressions.items() if k in needed]
    require(trace[-1]["name"]==key and len(trace)==len(needed),"invalid slice")
    return dict(target=target,field=key,basis=obj["why"],trace=trace)


def compare(binding,proposal):
    if not binding:
        return "unresolved"
    require(binding["target"]=={k:proposal[k] for k in ("quantity","unit")},"target mismatch")
    value = binding["trace"][-1]["value"]
    return ("agreement" if math.isclose(value,proposal["prediction"],rel_tol=1e-8,abs_tol=1e-10)
            else "disagreement")


def revise(order,task,context,infer):
    text = (io.compact(order)+"\nFocus solely on this subproblem: "+task+
            "\nNew calculation (tentative interpretation, verify applicability): "+io.compact(context)+
            "\nUse the original data. Check that the reasoning reproduces all relevant givens. "
            "Supply just this portion of the solution, with the key steps. Under 50 words.")
    msg = dict(format="text",text=text)
    return dict(text=content(infer("rethink","L1",msg,212),order),prompt=version(msg))


def combine(order,binding,parts,infer):
    text = (session.brief(order)+"\nExperimental evidence (check relevance): "+io.compact(binding)+
            "\nProvisional partial answers, possibly inconsistent:\n"+
            "\n".join(p[:740] for p in parts)+
            "\nResolve conflicts against all original data. Produce one self-contained answer, "
            "showing why every decision follows. Avoid repeating the same explanation.")
    msg = dict(format="text",text=text)
    return content(infer("synthesize","L1",msg,560),order),msg
