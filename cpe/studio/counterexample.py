"""Bounded differential checks. A disagreement is a hypothesis, never a QA verdict."""
from ..plant import version
from . import finite, ground, instruments as io, lab_worker

LIMIT = 900


def request(order,prompt):
    task = ("Complete only the indented body of rules(xs). From the original documents "
            "invent separate properties that a proposed design must satisfy. For each "
            "property imagine changing the proposal so just that property fails. Return a "
            "flat dict of short property names to Python booleans, same keys on every call. "
            "Input integers in order "+io.compact(order["fields"])+". Derive what actually "
            "happens. Check reported results and required outcomes separately. Encode exact "
            "whole-design obligations even when stated in words. A replacement overrides "
            "the normal rule only where applicable. Consider every source. No search, "
            "examples, comments or early rejection.")
    text = prompt(order,"rules",[],{},task).replace("with xs=[]","with xs in field order",1)
    return dict(format="python",start="def rules(xs):\n"+finite.unpack(order["fields"]),
                text=text.replace("<|","< |"))


def program(source,old,query):
    if not old.startswith(ground.HEADER):
        return None
    # Keep the point predicates intact. No generated code runs in the parent.
    tests = {
        "both": '    items["kept"] = prior\n    return items\n',
        "one": '    return {"difference": prior and sum(not b for b in items.values()) == 1}\n',
        "excluded": '    return {"difference": not prior and all(items.values())}\n',
        "alone": '    return items\n',
    }
    body = (ground.HEADER+"    items = rules(xs)\n"
            "    if not isinstance(items,dict) or not items or 'kept' in items:\n"
            "        return {}\n")
    if query=="alone":
        return body+tests[query]+"\n"+source
    return (body+"    prior = incumbent(xs)\n"+tests[query]+"\n"+source+
            "\n\ndef incumbent(xs):\n"+old.removeprefix(ground.HEADER))


def investigate(source,files,grid,first,sweep,point):
    """Search the actual domain. Locate at most one witness per direction."""
    report = dict(checker=version(files),rules=version(source),domain=version(grid),
                  first=first,selected=first,pairs={})
    if not lab_worker.bounded(grid):
        return report
    def search(query,axes):
        code = program(source,files["probe.py"],query)
        if code and lab_worker.valid({"probe.py":code},"probe",[]):
            r = sweep(code,axes)
            if r and r["ok"]:
                return r["value"]
        return None
    common = search("both",grid)
    if not common:
        return report
    report["joint"] = common
    focus = common["first"] or first
    report["reference"] = focus
    if not focus:
        return report
    # Keep the original order for product selection, prefer nearby points in diagnostics.
    axes = [sorted(a,key=lambda x:abs(x-y)) for a,y in zip(grid,focus,strict=True)]
    code = program(source,files["probe.py"],"both")
    def detail(xs):
        result = point(code,xs)
        flags = ground.checks(result) if result else None
        if flags and flags.keys()==common["hits"].keys():
            return dict(xs=xs,kept=flags["kept"],
                        failed=sorted(k for k,v in flags.items() if k!="kept" and not v))
    baseline = detail(focus)
    report["baseline"] = baseline
    prior = detail(first) if first and first!=focus else baseline
    report["prior"] = prior
    for query in ("one","excluded"):
        if query=="one" and prior and prior["kept"] and len(prior["failed"])==1:
            item = prior
        else:
            found = search(query,axes)
            if not found:
                continue
            item = detail(found["first"]) if found["first"] else None
        report["pairs"][query] = item
    if (common["first"] and baseline and baseline["kept"] and not baseline["failed"]
            and prior and prior["kept"] and len(prior["failed"])==1
            and report["pairs"].get("one")==prior):
        report["selected"] = common["first"]
    return report
