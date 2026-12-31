"""Post-seal only. Hold products fixed and vary the evidence available for one decision."""
import ast
from pathlib import Path
import sys
from unittest.mock import patch

from cpe.plant import decode,encode,read,require,version
from cpe.studio import contextual
from study_parts234 import assignments, replace
from study_recovery230 import evaluate
from study_outcome import receipts


def rename(draft,edit):
    # Restricted to one simple assignment and a fresh identifier within one function.
    tree = ast.parse(draft["text"])
    fn, = [s for s in tree.body if s.name==edit["unit"]]
    name = edit["source_name"]
    hits = [n for n in ast.walk(fn) if type(n) is ast.Name and n.id==name]
    require(sum(type(n.ctx) is ast.Store for n in hits)==1 and
            "independent_local" not in draft["text"] and
            all(not isinstance(n,ast.arg) or n.arg!=name for n in ast.walk(fn)),"ambiguous rename")
    for n in hits:
        n.id = "independent_local"
    return dict(draft,text=ast.unparse(tree)+"\n")


def prior_rule(order,base,donor,edit):
    def site(draft,line):
        return [(key,stmt) for key,stmt in assignments(draft["text"],{edit["unit"]})
                if stmt.lineno==line]
    for a,x in site(donor,edit["source_line"]):
        for b,y in site(base,edit["target_line"]):
            if a==b:
                text = replace(order,base["text"],y,x.value)
                if text:
                    return version(text)


def alternatives(order,base,donors,seen):
    # Bound additional tests to two distinct products even if multiple sites coincide.
    wanted = {c["name"] for c in base["trace"]["conditions"] if c["result"]!="passed"}
    for d in donors:
        for a in contextual.index(base,wanted):
            for b in contextual.index(d,wanted):
                with patch.object(contextual,"index",side_effect=[[a],[b]]):
                    _,choice = contextual.match(order,base,[d],seen)
                if choice:
                    yield choice
                    seen.add(choice[-1])


def study():
    report = decode(read(Path("records/e235/known.json")))["rows"]
    rows,material = {},{}
    for name,r in report.items():
        for mode in ("immediate","contextual"):
            arm = r["arms"][mode]
            for o in arm["opportunities"]:
                if o["decision"]!="propose" and not (
                        mode=="contextual" and o["decision"]=="ambiguous" and o["after"]==5):
                    continue
                era,ctx,key = name.split("/")
                order,old,calls = receipts(Path("records")/era,ctx,key)
                prefix = old["attempts"][:o["after"]]
                require(not any(t["route"]!="transplant" for t in arm["proposals"])
                        and prefix[-1]["selected"]==o["active"],"changed prefix")
                base = prefix[o["active"]-1]
                donors = [prefix[i-1] for i in o["inputs"]]
                seen = {p["text"] for p in prefix}
                log,choice = contextual.match(order,base,donors,seen)
                require(dict(log,after=len(prefix))==o,"different available evidence")
                label = name+"/"+mode
                row = rows[label] = dict(decision=log["decision"],base=o["active"],steps=[])
                cases = []
                if choice:
                    donor,edit,body = choice
                    require(version(body)==arm["proposals"][-1]["product"],"changed product")
                    without = [d for d in donors if d is not donor]
                    minus,other = contextual.match(order,base,without,seen)
                    alternate = rename(donor,edit)
                    renamed = [alternate if d is donor else d for d in donors]
                    plus,new = contextual.match(order,base,renamed,seen)
                    row.update(without=minus["decision"],renamed=plus["decision"],
                               same_product=bool(new and body==new[-1]),
                               same_names=prior_rule(order,base,donor,edit),
                               renamed_prior=prior_rule(order,base,alternate,edit))
                    variants = [choice]
                else:
                    require(len(calls)==5,"not terminal")
                    variants = alternatives(order,base,donors,seen)
                for source,edit,text in variants:
                    result = evaluate(order,text)
                    cases.append(text)
                    row["steps"].append(dict(source=source["number"],edit=edit,product=version(text),
                                        passed=result["trace"]["passed"]))
                    if len(cases)==2:
                        break
                material[label] = order,base["text"],cases
    return rows,material


def assess(material,root):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    result = {}
    for label,(order,base,changes) in material.items():
        era,_,key,_ = label.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        tests = decode(snapshot(root/era/"exam",pins)[key+".exam.json"])
        old = outcomes(order,base,tests)
        hits = [outcomes(order,t,tests) for t in changes]
        result[label] = dict(base=len(old),steps=[None if h is None else
                dict(passed=len(h),gain=len(h-old),loss=len(old-h)) for h in hits])
    return result


if __name__=="__main__":
    rows,material = study()
    if sys.argv[1:]:
        frozen,root = map(Path,sys.argv[1:])
        require(read(frozen)==encode(rows),"diagnostic changed")
        rows = assess(material,root)
    sys.stdout.buffer.write(encode(rows))
