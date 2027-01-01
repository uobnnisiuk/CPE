"""Research-only probes of dependency and scope, after fixing all 24 outputs."""
from pathlib import Path
import ast
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import instruments,salvage
from cross_unit257 import ROOT,opportunity
from study_outcome import receipts


def probe(order,body,rows):
    tests = [dict(name=a["name"],purpose=a["purpose"],
                  tests=[dict(args=[r[0]],expected=r[i+1]) for r in rows])
             for i,a in enumerate(order["api"])]
    return instruments.incident(dict(order,api=tests),body)


def study():
    order = decode(read(Path("examples/e257/q1.json")))
    # G1: adding a note (including a nested one) does not alter the wording.
    # Empty wordings keep their indices but do not form a group.
    rows = [([sample,"a"," ","[]"],["A","a","",""],[1,2])
            for sample in ("A","A[b]","A[[b]c]")]
    report = {}
    for b in "ab":
        mode = "basepairwork"+b
        provider,target,(body,slot,origin),seed = opportunity(mode)
        _,book,_ = receipts(ROOT,mode,"q1")
        view = dict(order,api=[a for a in order["api"] if a["name"]==provider])
        report["supply"+b] = dict(slot=slot,source=origin,body=version(body),
                                  probe=probe(view,body,rows))
        for d in book["attempts"]:
            if d["screen"]["checked"]==8:
                report[mode+str(d["number"])] = dict(body=version(d["text"]),
                                                   probe=probe(order,d["text"],rows))
    for label,row in decode(read(ROOT/"contrast.json")).items():
        body = row["trial"]["product"]
        screen = row["trial"]["public"]
        if screen["checked"]!=8:
            recovery = salvage.alternative(order,dict(text=body,screen=screen),True)
            report[label] = dict(skipped=True,recovery_available=bool(recovery))
            if recovery:
                plan,changed = recovery
                report[label]["separate"] = dict(original=version(body),plan=plan,product=changed,
                                                 screen=instruments.incident(order,changed))
            continue
        tree = ast.parse(body)
        calls = {f.name:[n.func.id for n in ast.walk(f)
                         if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
                         and n.func.id in (row["supplier"],"part_1")]
                 for f in tree.body if isinstance(f,ast.FunctionDef)}
        reads = sum(isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)
                    and n.id=="shared_value" for n in ast.walk(tree))
        if not label.startswith("pair"):
            provider,target,(supply,*_),seed = opportunity(row["mode"])
            require(supply.strip() in body and version(supply)==row["body"],"supply changed")
        report[label] = dict(body=version(body),calls=calls,loads=reads,probe=probe(order,body,rows))
    contrast = decode(read(ROOT/"contrast.json"))
    left,right = [contrast["use"+b] for b in "ab"]
    def consumer(entry):
        text = entry["trial"]["product"]
        prefix = "def "+entry["target"]+"(xs):"
        require(text.count(prefix)==1,"ambiguous boundary")
        return prefix+text.partition(prefix)[2]
    report["same_consumer"] = consumer(left)==consumer(right)
    return report


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    require(rows==decode(read(ROOT/"probes.json")),"public diagnostic drift")
    order = decode(read(Path("examples/e257/q1.json")))
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    scores = {}
    for k,v in rows.items():
        if isinstance(v,dict) and v.get("separate"):
            hits = outcomes(order,v["separate"]["product"],cases)
            scores[k] = None if hits is None else len(hits)
    return scores


if __name__=="__main__":
    rows = study()
    sys.stdout.buffer.write(encode(assess(rows,Path(sys.argv[1])) if sys.argv[1:] else rows))
