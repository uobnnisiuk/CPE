"""Compare only necessary conditions of the original public list examples.

No inferred expected values. Missing a measurement is not a failed element.
A positional gain never constitutes approval of the implementation.
"""
from ..generative.worker import exact
from ..plant import version
from . import instruments, salvage


def compare(order, base, proposal, sample):
    def skip(reason):
        return dict(decision="unknown", reason=reason)

    if not (salvage.observed(base) and salvage.observed(proposal)
            and set(base["trace"]["passed"])==set(proposal["trace"]["passed"])):
        return skip("different or incomplete public evidence")
    tests = [(api["name"],test) for api in order["api"] for test in api["tests"]]
    passed = set(base["trace"]["passed"])
    if not all(type(t["expected"]) is list for _,t in tests):
        return skip("not a list contract")
    if base["text"]==proposal["text"]:
        return dict(decision="same",reason="same text")
    if len(passed)==len(tests):
        return skip("public success")
    readings = []
    for d in (base,proposal):
        result = sample(order,d["text"])
        if result["source"]!=version(d["text"]) or not result["rows"]:
            return skip("no repeatable view")
        readings.append({version(v["xs"]):v["outputs"] for v in result["rows"].values()})
    changed = []
    for i,(name,t) in enumerate(tests,1):
        xs, expected = t["args"][0],t["expected"]
        a,b = [rows.get(version(xs),{}).get(name) for rows in readings]
        if not all(type(v) is list and exact(v,expected)==(i in passed) for v in (a,b)):
            return skip("unavailable or inconsistent")
        if exact(a,b):
            continue
        def hits(v):
            return {k for k,(x,y) in enumerate(zip(v,expected),1) if exact(x,y)}
        old,new = hits(a),hits(b)
        surplus = max(0,len(b)-len(expected))-max(0,len(a)-len(expected))
        changed.append(dict(case=i,name=name,input=xs,expected=expected,prior=a,proposal=b,
                            gained=sorted(new-old),lost=sorted(old-new),extra_delta=surplus))
    if not changed:
        return dict(decision="same",reason="same public outputs")
    def harm(change):
        return bool(change["lost"] or change["extra_delta"]>0)
    up = any(c["gained"] for c in changed)
    down = any(map(harm,changed))
    decision = ("mixed" if up else "protect") if down else ("advance" if up else "unknown")
    focus = min(changed,key=lambda c:(not harm(c),not c["gained"],len(instruments.compact(c)),c["case"]))
    return dict(decision=decision,focus=focus,changes=changed)


def prompt(report, active, message):
    """Use at most one distinguishing example, even if the rejected work is longer."""
    if report["decision"] not in ("advance","protect","mixed"):
        return ""
    fact = dict(report["focus"],active=active)
    note = ("\nTwo drafts failed the same public test. Positions count from one. "
            "Only expected comes from the order. Use the difference to reconsider "
            "the general computation. Neither output is a reference. Preserve required "
            "behavior. Do not fit examples. Data: "+instruments.compact(fact).replace("<|","< |"))
    if len(note.encode())<=1000 and len((message["text"]+note).encode())<=5800:
        return note
    return ""
