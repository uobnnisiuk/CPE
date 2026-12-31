"""Post-hoc sensitivity, not a new operating policy. Never modify a production ledger."""
import ast
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import contextual
from study_outcome import receipts
from study_recovery230 import evaluate


def study():
    root = Path("records/e234")
    order,book,calls = receipts(root,"baseunitb","q2")
    drafts = book["attempts"]
    require(len(calls)==len(drafts)==5 and all(d["selected"]==d["number"] for d in drafts),
            "different baseline")
    tests = [t["args"] for a in order["api"] for t in a["tests"]]
    singles = [[i] for i in range(1,len(tests)+1)]
    groups = [[i for i,t in enumerate(tests,1) if t==x] for x in tests]
    masks = sorted(set(map(tuple,[[],*singles,*groups])))
    anchors,choices = [],[]
    for d in drafts[-2:]:
        others = drafts[:d["number"]-1]
        _,(_,edit,text) = contextual.match(order,d,others,{s["text"] for s in drafts})
        anchors.append((d,edit,text))
    for mask in masks:
        def decision(d):
            rows = [t for t in d["trace"]["conditions"] if t["id"] not in mask]
            return contextual.defer(dict(trace=dict(conditions=rows)),5-d["number"])
        slot = next(d["number"] for d,_,_ in anchors if not decision(d))
        choices.append(dict(omitted=list(mask),slot=slot))
    current,edit,variant = anchors[-1]
    def uncapped(text):
        # Researcher-selected intervention, outside the controller.
        tree = ast.parse(text)
        call, = [n for n in ast.walk(tree) if isinstance(n,ast.Call) and
                 isinstance(n.func,ast.Name) and n.func.id=="min"]
        require(len(call.args)==2 and type(call.args[0]) is ast.Name and
                type(call.args[1]) is ast.Constant and not call.keywords and
                call.lineno==call.end_lineno,"different intervention")
        lines = text.splitlines(keepends=True)
        line = lines[call.lineno-1].encode()
        lines[call.lineno-1] = (line[:call.col_offset]+call.args[0].id.encode()+
                                 line[call.end_col_offset:]).decode()
        return "".join(lines)
    versions = dict(neither=uncapped(current["text"]),source=uncapped(variant),
                    recipient=current["text"],both=variant)
    records = {}
    for label,text in versions.items():
        v = evaluate(order,text)
        records[label] = dict(product=version(text),public=v["trace"]["passed"])
    require(records["neither"]["public"]==anchors[0][0]["trace"]["passed"] and
            records["source"]["public"]==evaluate(order,anchors[0][2])["trace"]["passed"],
            "other public effects")
    return dict(choices=choices,variants=records),order,versions


if __name__=="__main__":
    report,order,versions = study()
    if sys.argv[1:]:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        pin,root = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"comparison changed")
        pins = decode(read(Path("records/e234/results.json")))["criteria"]
        tests = decode(snapshot(root/"e234/exam",pins)["q2.exam.json"])
        hits = {k:outcomes(order,t,tests) for k,t in versions.items()}
        union = set.union(*(s for k,s in hits.items() if k!="both"))
        report = dict(scores={k:len(v) for k,v in hits.items()},earlier_union=len(union),
                      only_together=len(hits["both"]-union),lost=len(union-hits["both"]))
    sys.stdout.buffer.write(encode(report))
