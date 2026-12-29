"""Synthesize a small missing consumer from aligned public sequences.

Only evaluate standard comparisons on public integers here. Installation
and exercise of the assembled Python remain subject to the full DAG gate.
"""
from itertools import combinations
import operator

from ..plant import encode, version
from . import bridge

OPS = (("==",operator.eq),("!=",operator.ne),("<",operator.lt),(">",operator.gt),
       ("<=",operator.le),(">=",operator.ge))


def rows(job):
    for group,e in enumerate(job["examples"]):
        peak = floor = prior = None
        for i,(item,now) in enumerate(zip(e["xs"],e["history"],strict=True)):
            yield group, {"now":now,"prior":prior,"item":item,"0":0,"i":i,"i+1":i+1,
                          "peak":peak,"floor":floor}
            prior = now
            peak = now if peak is None else max(peak,now)
            floor = now if floor is None else min(floor,now)


def guards(events):
    # Only compare prefix aggregates to the current value.
    pairs = [*combinations(("now","item","prior","0"),2),("now","peak"),("now","floor")]
    for a,b in pairs:
        for sign,fn in OPS:
            mask = 0
            for i,(_,r) in enumerate(events):
                if r[a] is not None and r[b] is not None and fn(r[a],r[b]):
                    mask |= 1<<i
            if 0 < mask < (1<<len(events))-1:
                head = "i > 0 and " if {a,b}&{"prior","peak","floor"} else ""
                yield mask,head+f"{a} {sign} {b}",{a,b}


def match(job, *, alternatives=False):
    """Count ties at the first matching width. Optionally expose a small complete set."""
    wanted = [e["needed"] for e in job["examples"]]
    events = list(rows(job))
    count = sum(map(len,wanted))
    if sum(map(bool,wanted))<2 or count>len(events)-2:
        return
    atoms = list(guards(events))
    for width in (1,2):
        matches = []
        for subset in combinations(atoms,width):
            mask = subset[0][0] & subset[-1][0]
            if mask.bit_count()!=count or width==2 and mask in (subset[0][0],subset[1][0]):
                continue
            names = subset[0][2]|subset[-1][2]
            selected = [(k,r) for i,(k,r) in enumerate(events) if mask & (1<<i)]
            for column in ("now","item","i","i+1"):
                if not (names|{column}) & {"now","prior","peak","floor"}:
                    continue
                result = [[] for _ in wanted]
                for k,r in selected:
                    result[k].append(r[column])
                if result==wanted:
                    matches.append(column+" if "+" and ".join(g[1] for g in subset)+" else None")
        if matches:
            expr = matches[0]
            edit = dict(kind="filter",provider=job["provider"],target=job["target"],
                        alignment=version(job["examples"]),width=width,ties=len(matches),emit=expr)
            if alternatives and len(matches)<=8:
                edit["alternatives"] = matches
            return edit


def render(edit):
    body = bridge.assemble(edit,encode(dict(emit=edit["emit"])).decode())
    for name,func in (("peak","max"),("floor","min")):
        if name in edit["emit"]:
            body = body.replace("    out = []",f"    {name} = None\n    out = []").replace(
                "        if emit is not None:",
                f"        {name} = {func}({name},now) if i else now\n        if emit is not None:")
    return body
