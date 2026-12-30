"""Count under a predicate independent of the rule that ends a group (E222)."""
from itertools import product

from ..plant import require
from . import intervals, projection


def segments(events, mask, mode):
    if mode=="run":
        return intervals.groups(events,mask)
    groups = []
    pending = []
    for i,(k,row) in enumerate(events):
        if row["i"]==0:
            pending = []
        cut = mask & (1<<i)
        if mode=="before" and cut and pending:
            groups.append((k,pending))
            pending = []
        pending.append(row)
        last = i+1==len(events) or events[i+1][0]!=k
        if (mode!="before" and cut) or (last and mode!="closed"):
            groups.append((k,pending))
            pending = []
    return groups


def candidates(job):
    events = list(projection.rows(job))
    predicates = list(projection.guards(events))
    wanted = [e["needed"] for e in job["examples"]]
    sizes = [i for i,ys in enumerate(wanted) for _ in ys]
    for mode,(mask,cut,fields) in product(("run","before","closed","after"),predicates):
        groups = segments(events,mask,mode)
        if [i for i,_ in groups]!=sizes:
            continue
        for flags,guard,used in predicates:
            if not (fields|used).intersection(("now","prior","floor","peak")):
                continue
            values = {(k,r["i"]):(flags>>i)&1 for i,(k,r) in enumerate(events)}
            observed = [[] for _ in wanted]
            for k,block in groups:
                observed[k].append(sum(values[k,r["i"]] for r in block))
            if observed==wanted:
                yield dict(mode=mode,cut=cut,guard=guard)


def render(job,edit):
    # The two predicates come only from projection.guards (no untrusted text).
    expr = "(1 if "+edit["cut"]+" else 0, 1 if "+edit["guard"]+" else 0)"
    code = projection.render(dict(job,emit=expr))
    mode = edit["mode"]
    body = code.removesuffix("    return out\n")
    require(body!=code,"projection template changed")
    body += "    totals = []\n    part = []\n    for pair in out:\n"
    if mode=="run":
        body += ("        if pair[0]:\n            part.append(pair[1])\n"
                 "        elif part:\n            totals.append(sum(part))\n            part = []\n")
    else:
        close = "            totals.append(sum(part))\n            part = []\n"
        if mode=="before":
            body += "        if pair[0] and part:\n"+close
        body += "        part.append(pair[1])\n"
        if mode!="before":
            body += "        if pair[0]:\n"+close
    if mode!="closed":
        body += "    if part:\n        totals.append(sum(part))\n"
    return body+"    return totals\n"
