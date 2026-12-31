"""Post-seal only. Compare two complete submissions in one response."""
import ast
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, salvage
from cpe.studio.work import content
from study_choices228 import history
from study_outcome import receipts


def split(order, draft):
    require(draft["screen"] == dict(checked=0, verdict="Fail",
            errors=["ValueError function set mismatch"]), "different stop")
    text = content(draft["text"], order)
    names = {a["name"] for a in order["api"]}
    nodes = ast.parse(text).body
    require(len(nodes) == 2*len(names) and all(type(f) is ast.FunctionDef and
            not f.decorator_list for f in nodes), "not two sets")
    cut = nodes[len(names)].lineno-1
    lines = text.splitlines(keepends=True)
    for label, block in (("first",lines[:cut]),("last",lines[cut:])):
        source = content("".join(block), order)
        require({f.name for f in ast.parse(source).body} == names, "incomplete group")
        yield (draft["calls"],label), source


def evaluate(order, source):
    text = content(source,order)
    trace = branching.trace(order,instruments.incident(order,text))
    return dict(text=text, trace=trace, units=branching.files(text,trace["calls"]))


def route(order, groups, strategy):
    rows, texts = [], []
    active = current = None
    used = 0

    def add(label, d, *, join=False):
        nonlocal active, current
        gained = set(d["trace"]["passed"])
        prior = set(active["trace"]["passed"]) if active else set()
        keep = not active or (salvage.observed(d) and
                              (gained>prior if join else gained>=prior))
        base = current
        if keep:
            active, current = d, len(rows)+1
        rows.append(dict(input=label,product=version(d["text"]),base=base,selected=current,
                         observed=salvage.observed(d),public=sorted(gained)))
        texts.append(d["text"])
        return keep

    for (slot,part), other in groups.items():
        if strategy not in (part, "both"):
            continue
        if add([slot,part],other) or not all(map(salvage.observed,(active,other))):
            continue
        choice = next(salvage.joins(order,active,other),None)
        if choice and used<3:
            edit, source = choice
            if content(source,order) not in texts:
                used += 1
                add([current,len(rows),edit],evaluate(order,source),join=True)
    return rows,texts


def study(root, exam=None):
    runs, pending = {}, {}
    for block in "ab":
        order,book,_ = receipts(root,"basealone"+block,"q1")
        trials = book["attempts"]
        originals = [d["text"] for d in trials]
        require(len(trials)==5,"missing trials")
        for kind in ("unit","collect","resume"):
            other,b,_ = receipts(root,"base"+kind+block,"q1")
            require(other==order and originals==[d["text"] for d in b["attempts"]],
                    "different production")
        groups = {key:evaluate(order,t) for d in trials for key,t in split(order,d)}
        require(len(groups)==10,"missing groups")
        for strategy in ("first","last","both"):
            name = block+"-"+strategy
            runs[name],texts = route(order,groups,strategy)
            pending[name] = order,texts
    if not exam:
        return runs
    require(encode(runs)==read(root/"recovery.json"),"public selection changed")
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    cases = decode(snapshot(exam,decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    n = sum(map(len,cases.values()))
    cache, grades = {}, {}
    for name,(order,texts) in pending.items():
        for t in texts:
            if t not in cache:
                result = outcomes(order,t,cases)
                cache[t] = (result,set()) if result is not None else (set(),set(range(1,n+1)))
        grades[name] = history(runs[name],[cache[t] for t in texts],n)
        if name.endswith("-both"):
            # A retrospective count, never nominate a source by its score.
            require(all(len(r["input"])==2 for r in runs[name]) and
                    all(not any(v["uses"] for v in evaluate(order,t)["trace"]["calls"].values())
                        for t in texts),"dependent or mixed source")
            require(all(not cache[t][1] for t in texts),"unknown denominator")
            offset,summary = 0,{}
            for api in order["api"]:
                key = api["name"]
                axis = set(range(offset+1,offset+1+len(cases[key])))
                observed = [axis & cache[t][0] for t in texts]
                summary[key] = dict(highest=max(map(len,observed)),union=len(set().union(*observed)))
                offset += len(axis)
            require(sum(v["union"] for v in summary.values())==grades[name]["observed_union"],
                    "inconsistent total")
            grades[name]["interfaces"] = summary
    return grades


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
