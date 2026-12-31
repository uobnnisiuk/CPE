"""Post-seal diagnostic, never loaded by the production controller."""
import ast
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import salvage
from study_outcome import receipts
from study_recovery230 import evaluate


def separate(order, draft):
    """Only rename explicit function locals with no nested binding of that name."""
    if (draft["screen"]!=dict(verdict="Fail",checked=0,errors=["ValueError function reference"])
            or len(draft["text"].encode())>8192):
        return
    tree = ast.parse(draft["text"])
    public = {a["name"] for a in order["api"]}
    if (not all(type(fn) is ast.FunctionDef for fn in tree.body)
            or sorted(fn.name for fn in tree.body)!=sorted(public)):
        return
    names = {n.id for n in ast.walk(tree) if isinstance(n,ast.Name)}
    params = {n.arg for n in ast.walk(tree) if isinstance(n,ast.arg)}
    edits = []
    for fn in tree.body:
        nodes = [n for s in fn.body for n in ast.walk(s)]
        if any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.Global,
                             ast.Nonlocal,ast.NamedExpr,ast.Import,ast.ImportFrom)) for n in nodes):
            return
        stores = {t.id for s in fn.body if type(s) is ast.Assign
                  for t in s.targets if type(t) is ast.Name}
        for old in sorted(public & stores):
            fresh = "local_"+old
            if fresh in names|params|public or old in params:
                return
            for n in nodes:
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id==old:
                    return
                if isinstance(n,ast.comprehension) and any(isinstance(t,ast.Name) and t.id==old
                                                         for t in ast.walk(n.target)):
                    return
            for n in nodes:
                if isinstance(n,ast.Name) and n.id==old:
                    n.id = fresh
            edits.append(dict(function=fn.name,old=old,new=fresh))
    if edits:
        body = ast.unparse(tree)
        require(ast.dump(tree)==ast.dump(ast.parse(body)),"syntax drift")
        yield dict(kind="local",names=edits),body


def route(order, drafts, convert):
    original = drafts[drafts[-1]["selected"]-1]
    require(salvage.observed(original),"missing baseline")
    before = set(original["trace"]["passed"])
    items = list(drafts)
    tests = []

    def exercise(op, i, edit, text):
        result = evaluate(order,text)
        hit = set(result["trace"]["passed"])
        take = salvage.observed(result) and hit>before
        tests.append(dict(action=op,source=i,edit=edit,body=result["text"],
                          observed=salvage.observed(result),public=sorted(hit),take=take))
        return result,take

    if convert:
        for i,d in enumerate(drafts,1):
            proposal = next(convert(order,d),None)
            if proposal:
                items[i-1],accepted = exercise("local",i,*proposal)
                if accepted:
                    return tests
                break
    for i,d in enumerate(items,1):
        if not salvage.observed(d):
            continue
        pair = next(salvage.joins(order,original,d),None)
        if pair:
            exercise("transfer",i,*pair)
            break
    return tests


def study():
    result = {}
    for mode in ("baseunita","baseunitb","basealonea","basealoneb"):
        order,book,_ = receipts(Path("records/e232"),mode,"q1")
        drafts = book["attempts"]
        result[mode] = dict(prior=version(book["current"]),
                            proposals={label:route(order,drafts,method) for label,method in
                                       (("original",None),("single",salvage.unshadow),("nested",separate))})
    return result


def assess(report, exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    root = Path("records/e232")
    pins = decode(read(root/"results.json"))["criteria"]
    cases = decode(snapshot(exam,pins)["q1.exam.json"])
    results = {}
    for mode,row in report.items():
        order,book,_ = receipts(root,mode,"q1")
        held = outcomes(order,book["current"],cases)
        source = [outcomes(order,d["text"],cases) for d in book["attempts"]]
        union = set().union(*(s for s in source if s is not None))
        by_method = {}
        for method,trials in row["proposals"].items():
            state = held
            values = []
            seen = union.copy()
            for t in trials:
                hit = outcomes(order,t["body"],cases)
                if t["take"]:
                    state = hit
                values.append(None if hit is None else dict(passed=len(hit),over_observed=len(hit-seen),
                              gained=len(hit-held),lost=len(held-hit)))
                if hit is not None:
                    seen.update(hit)
            by_method[method] = dict(final=None if state is None else len(state),steps=values)
        results[mode] = dict(before=len(held),original_union=len(union),missing=source.count(None),
                             methods=by_method)
    return results


if __name__=="__main__":
    report = study()
    if sys.argv[1:]:
        pin,exam = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"public interventions changed")
        report = assess(report,exam)
    sys.stdout.buffer.write(encode(report))
