"""Produce only the missing projection. Public examples witness a possible join, not a law."""
from ..generative.formula import contained
from ..plant import version
from . import construct, instruments, links, pool

SLOTS = {"history","out","i","item","now","prior","emit"}


def opportunity(order,d):
    if (order.get("linkage")!="dag/1" or d["screen"]["verdict"]=="Pass"
            or not d["units"] or SLOTS.intersection(d["units"])):
        return
    task = construct.frontier(order,d)
    if not task:
        return
    target,_,available = task
    eligible = pool.complete(d).intersection(available)
    if len(eligible)!=1:
        return
    provider, = eligible
    return aligned(order,provider,target)


def aligned(order,provider,target):
    """Pair the two public specifications. This says nothing about the implementation."""
    apis = {a["name"]:a for a in order["api"]}
    given = {version(t["args"]):t["expected"] for t in apis[provider]["tests"]}
    examples = []
    for t in apis[target]["tests"]:
        xs, = t["args"]
        output = given.get(version(t["args"]))
        goal = t["expected"]
        if not all(type(seq) is list and all(type(x) is int for x in seq)
                   for seq in (xs,output,goal)):
            return
        if len(output)!=len(xs) or len(goal)>len(xs):
            return
        examples.append(dict(xs=xs,history=output,needed=goal))
    if sum(bool(e["xs"]) for e in examples)<2 or not any(e["needed"] for e in examples):
        return
    return dict(target=target,provider=provider,examples=examples)


def prompt(order,job):
    name = job["target"]
    other = job["provider"]
    text = ("Complete only the missing rule for "+name+" from the original contract. "
            "The runner already calls "+other+"(xs) once, saving its result as history. "
            "At each input position i (zero based), item=xs[i], now=history[i], "
            "prior=history[i-1] if i>0 else None. The whole lists xs and history are available. "
            "Choose one Python expression giving the integer to append for this input position, "
            "or None to skip. Use the provided calculation. Consider precisely when a rule applies "
            "and what the earlier and later values represent. No statements, assignments, "
            "comments, or hardcoded examples. JSON key emit. Order data:\n"+
            instruments.compact(order)+"\nAligned public observations:\n"+
            instruments.compact(job["examples"]))
    if len(text)>7300:
        return
    return dict(format="json",text=text.replace("<|","< |"),
                schema=links.format_object(dict(emit=dict(type="string"))))


def assemble(job,reply):
    """No parsing or execution of untrusted Python outside the existing isolated inspector."""
    answer = links.read_reply(reply,["emit"])
    expr = answer and answer["emit"]
    if not contained(expr) or len(expr)>640:
        return
    return ("def "+job["target"]+"(xs):\n"
            "    history = "+job["provider"]+"(xs)\n"
            "    out = []\n"
            "    for i, item in enumerate(xs):\n"
            "        now = history[i]\n"
            "        prior = history[i-1] if i else None\n"
            "        emit = ("+expr.strip()+")\n"
            "        if emit is not None:\n"
            "            out.append(emit)\n"
            "    return out\n")
