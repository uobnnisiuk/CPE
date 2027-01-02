"""Post-seal only. Did observation replace work? Compare actual calls and scope."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import pool,salvage
from cpe.studio.lineage import Lineage
from study_duties251 import report
from study_location263 import fingerprint
from study_observe265 import inspect
from study_outcome import receipts
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune","baseremainder")


def trace(order,book,calls,tests):
    row = inspect(order,book,calls)
    require(not row.pop("notice") and not row.pop("crossing"),"outside this arm")
    row.update(parts=[],carried=None,assembly=None)
    if not book:
        return row
    nodes = list(ordered(Lineage(**book["trial_graph"])))
    drafts = book["attempts"]
    fresh = 0
    decisions = [n for n in nodes if n["kind"]=="opportunity" and "retry" in n["value"]]
    for i,n in enumerate(nodes):
        kind,v = n["kind"],n["value"]
        if kind=="retention":
            fresh += 1
        if kind=="exposure":
            earlier, = decisions
            require(nodes.index(earlier)<i and not any(t["kind"]=="duty-spec" for t in nodes[:i]),
                    "changed retry decision or late observation")
        if kind=="duty-carry":
            d = drafts[v["step"]-1]
            require(not row["carried"] and v["step"]<=fresh and d["decision"] in n["parents"]
                    and salvage.observed(d) and pool.complete(d)=={v["target"]}
                    and not d["trace"]["calls"][v["target"]]["uses"],"insufficient coverage")
            row["carried"] = dict(v,body=version(d["units"][v["target"]]),slot=d["calls"])
        if kind=="duty-result":
            row["parts"].append(dict(slot=v["slot"],name=v["target"],
                                passed=v["passed"],kept=v["retained"]))
    for node in decisions:
        row["decision"] = node["value"]
    if row["carried"]:
        carried = row["carried"]
        name = carried["target"]
        first = drafts[carried["step"]-1]
        require(all(p["name"]!=name for p in row["parts"]),"repurchase")
        joined = [d for d in drafts if d["plan"]["route"]=="assemble"]
        if joined:
            link, = joined
            last = drafts[drafts[-1]["selected"]-1]
            row["assembly"] = dict(step=link["number"],slot=link["calls"],
                same=link["units"].get(name)==first["units"][name],
                final=last["units"].get(name)==first["units"][name])
            for title,d in (("source",first),("link",link),("last",last)):
                scope = set(d["trace"]["passed"]) if salvage.observed(d) else None
                if tests and scope is not None:
                    from study_movement153 import outcomes
                    scope = outcomes(order,d["text"],tests)
                if title=="source":
                    prior = scope
                row[title] = None if scope is None else dict(count=len(scope),
                          gained=None if prior is None else len(scope-prior),
                          lost=None if prior is None else len(prior-scope))
    return row


def audit(root,exam=None):
    data = decode(read(root/"results.json"))
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,data["criteria"])
    rows = {}
    for b in "ab":
        mode,control = "baseremainder"+b,"basepairwork"+b
        rows[mode] = {}
        for key in data["arms"][mode]:
            order,book,calls = receipts(root,mode,key)
            earlier,base,baseline = receipts(root,control,key)
            require(order==earlier,"order drift")
            row = trace(order,book,calls,decode(bank[key+".exam.json"]) if exam else None)
            n = next((j for j,(x,y) in enumerate(zip(baseline,calls)) if fingerprint(x)!=fingerprint(y)),
                     min(len(baseline),len(calls)))
            row["matched"] = dict(control=control,identical=n,before=len(baseline),after=len(calls),
                                  displaced=[c["node"] for c in baseline[n:]],
                                  actual=[c["node"] for c in calls[n:]],
                                  same_product=bool(base and book and base["current"]==book["current"]))
            rows[mode][key] = row
    return rows


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("report","audit"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
