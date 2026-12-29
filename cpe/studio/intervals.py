"""Change the scope of an aligned consumer from single events to consecutive runs."""
from itertools import combinations, groupby
from operator import itemgetter

from ..plant import version
from . import projection

COLUMNS = ("i","i+1","now","item")
AUX = {"peak","floor","indices","start","end","pos"}


def groups(events,mask):
    # A boundary between two public examples is always a new run.
    def key(entry):
        i,(sequence,_) = entry
        return sequence,bool(mask & (1<<i))
    return [(k,[event for _,(_,event) in block])
            for (k,active),block in groupby(enumerate(events),key) if active]


def reductions(blocks):
    for edge,offset in (("first",0),("last",-1)):
        for name in COLUMNS:
            yield edge,name,[rows[offset][name] for k,rows in blocks]
    yield "count","i",[len(rows) for k,rows in blocks]
    for name in ("now","item"):
        yield "sum",name,[sum(map(itemgetter(name),rows)) for k,rows in blocks]


def match(job, *, report_ties=False):
    wanted = [e["needed"] for e in job["examples"]]
    if sum(map(bool,wanted))<2:
        return
    events = list(projection.rows(job))
    atoms = list(projection.guards(events))
    required = [i for i,ys in enumerate(wanted) for _ in ys]
    values = [y for ys in wanted for y in ys]
    for width in (1,2):
        solutions = {}
        for tests in combinations(atoms,width):
            mask = tests[0][0] & tests[-1][0]
            if mask.bit_count()<=len(required) or width==2 and mask in (tests[0][0],tests[1][0]):
                continue
            blocks = groups(events,mask)
            if [k for k,_ in blocks]!=required:
                continue
            fields = tests[0][2]|tests[-1][2]
            for edge,name,found in reductions(blocks):
                if values==found and (fields|{name}) & {"now","prior","peak","floor"}:
                    solutions.setdefault((mask,edge,name),[]).append(" and ".join(t[1] for t in tests))
        if solutions:
            # Several guards may encode the same *observed* segmentation. Retain all
            # in the proposal. Never choose between different segmentations or reducers.
            if len(solutions)!=1:
                return {"ambiguous": True} if report_ties else None
            (mask,edge,name),guards = next(iter(solutions.items()))
            return dict(kind="interval",target=job["target"],provider=job["provider"],
                        alignment=version(job["examples"]),selected=hex(mask),width=width,
                        bounds=edge,column=name,guards=guards,guard=guards[0])


def render(edit):
    """Reuse the existing filtering pass, then summarize each contiguous block."""
    template = projection.render(dict(edit,emit="i if "+edit["guard"]+" else None"))
    head = template.removesuffix("    return out\n")
    if head==template:
        return None
    name = edit["column"]
    edge = edit["bounds"]
    if edge=="count":
        value = "end-start+1"
    elif edge=="sum":
        value = "sum("+{"now":"history","item":"xs"}[name]+"[start:end+1])"
    else:
        idx = {"first":"start","last":"end"}[edge]
        value = {"i":idx,"i+1":idx+"+1","now":"history["+idx+"]","item":"xs["+idx+"]"}[name]
    return head+"""    indices = out
    out = []
    for pos, end in enumerate(indices):
        if not pos or end != indices[pos-1]+1:
            start = end
        if pos+1 == len(indices) or indices[pos+1] != end+1:
            out.append("""+value+""")
    return out
"""
