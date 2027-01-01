"""Recover the exploratory opportunity denominators without selecting on private scores."""
import ast
from pathlib import Path
import sys
from cpe.plant import decode,encode,read
from cpe.studio import interventions,salvage
from study_access264 import histories
from cross_pair264 import panel,results


def link(body,i,j):
    tree = ast.parse(body)
    first, = [n for n in ast.walk(tree) if isinstance(n,ast.stmt) and n.lineno==i+1]
    second, = [n for n in ast.walk(tree) if isinstance(n,ast.stmt) and n.lineno==j+1]
    if isinstance(first,(ast.If,ast.For)) and second in ast.walk(first):
        return "control"
    if (isinstance(first,(ast.Assign,ast.AugAssign)) and first.end_lineno==i+1
            and second.end_lineno==j+1):
        writes = {n.id for n in ast.walk(first) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store)}
        reads = {n.id for n in ast.walk(second) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)}
        if writes & reads:
            return "data"


def connected(a,b):
    if max(len(a.encode()),len(b.encode()))>4096:
        return False
    x,y = a.split("\n"),b.split("\n")
    positions = [i for i,(s,t) in enumerate(zip(x,y)) if s!=t]
    if len(x)!=len(y) or len(positions)!=2:
        return False
    if any(x[k].strip()==y[k].strip() or len(x[k])-len(x[k].lstrip())!=
           len(y[k])-len(y[k].lstrip()) for k in positions):
        return False
    try:
        relation = link(a,*positions)
        return bool(relation and relation==link(b,*positions))
    except (ValueError,SyntaxError,OverflowError,RecursionError):
        return False


def windows():
    rows = dict(local=[],dependent=[])
    for label,o,ds,_ in histories():
        for i,b in enumerate(ds):
            if not salvage.observed(b) or b["screen"]["verdict"]!="Fail":
                continue
            prior = [d for d in reversed(ds[:i]) if d["units"]!=b["units"] and salvage.observed(d)]
            if not prior:
                continue
            a = prior[0]
            if a["units"].keys()==b["units"].keys():
                diff = {k for k,v in b["units"].items() if a["units"][k]!=v}
                if len(diff)==2 and any(all(set(d["trace"]["calls"][k]["uses"]) & diff
                                           for d in (a,b)) for k in diff):
                    rows["dependent"].append([label,a["number"],b["number"],
                                              bool(interventions.coupled(o,ds[:i+1]))])
            name = interventions.focus(o,b)
            if not name:
                continue
            a = next((d for d in prior if interventions.focus(o,d)==name),None)
            if (a and a["units"].keys()==b["units"].keys() and
                    all(a["units"][k]==s for k,s in b["units"].items() if k!=name)):
                rows["local"].append([label,a["number"],b["number"],name,
                                      connected(a["units"][name],b["units"][name])])
    return rows


def attribution(private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for n,key,o,products in panel():
        pins = decode(read(Path(f"records/e{n}/results.json")))["criteria"]
        tests = decode(snapshot(private/f"e{n}/exam",pins)[key+".exam.json"])
        sets = {k:outcomes(o,source,tests) for k,source in products.items()}
        i = 1
        for a in o["api"]:
            name = a["name"]
            stop = i+len(tests[name])
            rows[name] = results({k:h & set(range(i,stop)) for k,h in sets.items()})
            i = stop
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(attribution(Path(sys.argv[1])) if sys.argv[1:] else windows()))
