"""Retrospective diagnostic only. Never execute a rejected module or a bare fragment."""
import ast
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import Halt,decode,digest,encode,read,require,version
from cpe.studio import interventions,pool,salvage
from cpe.studio.work import content
from study_outcome import receipts
from study_recovery230 import evaluate

ARITH = (ast.Name,ast.Load,ast.BinOp,ast.UnaryOp,ast.Constant,ast.Add,ast.Sub,ast.Mult,
         ast.FloorDiv,ast.Mod,ast.USub,ast.UAdd)


def assignments(text,wanted):
    if len(text.encode())>16001:
        return
    try:
        tree = ast.parse(text)
    except (ValueError,SyntaxError,RecursionError,OverflowError):
        return
    for fn in tree.body:
        if not isinstance(fn,ast.FunctionDef) or fn.name not in wanted:
            continue
        statements = (s for s in ast.walk(fn) if isinstance(s,ast.Assign))
        for s in sorted(statements,key=lambda x:(x.lineno,x.col_offset)):
            if (s.lineno!=s.end_lineno or len(s.targets)!=1 or
                    type(s.targets[0]) is not ast.Name or type(s.value) is not ast.BinOp):
                continue
            nodes = list(ast.walk(s.value))
            if len(nodes)>32 or any(type(n) not in ARITH or
                    type(n) is ast.Constant and type(n.value) is not int for n in nodes):
                continue
            names = sorted({n.id for n in nodes if type(n) is ast.Name})
            if names:
                yield (fn.name,s.targets[0].id,names),s


def replace(order,base,target,value):
    # A single AST substitution, retaining the exact other lines of the valid draft.
    lines = base.splitlines(keepends=True)
    if len(lines)>256:
        return
    index = target.lineno-1
    old = lines[index].encode()
    a,b = target.value.col_offset,target.value.end_col_offset
    changed = list(lines)
    changed[index] = (old[:a]+ast.unparse(value).encode()+old[b:]).decode()
    if list(interventions.edits(lines,changed))!=[(index,index+1,index,index+1)]:
        return
    try:
        result = content("".join(changed),order)
        tree = ast.parse(base)
        matches = [n for n in ast.walk(tree) if isinstance(n,ast.Assign)
                   and (n.lineno,n.col_offset)==(target.lineno,target.col_offset)]
        if len(matches)==1:
            matches[0].value = value
            if ast.dump(tree)==ast.dump(ast.parse(result)):
                return result
    except (SyntaxError,ValueError,RecursionError,OverflowError,Halt):
        return


def diagnostic(order,book,allowance):
    drafts = book["attempts"]
    end = drafts[drafts[-1]["selected"]-1]
    base = end["text"]
    require(base==book["current"],"terminal product")
    if not salvage.observed(end) or end["screen"]["verdict"]=="Pass":
        return dict(reason="no observed unfinished terminal product"),[]
    wanted = {a["name"] for a in order["api"]}-pool.complete(end)
    stopped = [d for d in drafts[:end["number"]-1] if d["screen"]["checked"]==0
               and d["screen"]["verdict"]=="Fail"]
    row = dict(base=end["number"],stops=[d["number"] for d in stopped],steps=[])
    current = list(assignments(base,wanted))
    done = {d["text"] for d in drafts}
    extra = []
    for d in stopped:
        for signature,source in assignments(d["text"],wanted):
            for key,target in current:
                if signature!=key or ast.dump(target.value)==ast.dump(source.value):
                    continue
                if len(extra)>=min(2,8-len(drafts),allowance):
                    return row,extra
                candidate = replace(order,base,target,source.value)
                if not candidate or candidate in done:
                    continue
                done.add(candidate)
                proposal = evaluate(order,candidate)
                extra.append(candidate)
                passed = proposal["trace"]["passed"]
                full = salvage.observed(proposal) and len(passed)==len(end["trace"]["conditions"])
                row["steps"].append(dict(source=d["number"],line=source.lineno,receiver=target.lineno,
                                  local=key[1],unit=key[0],reads=key[2],product=version(candidate),
                                  public=passed,observed=salvage.observed(proposal),full=full))
                if full:
                    return row,extra
    return row,extra


def study():
    names = list(decode(read(Path("records/e233/margin.json")))["rows"])
    names += [f"e234/base{kind}{b}/{q}" for kind in ("alone","unit") for b in "ab" for q in ("q1","q2")]
    rows,materials,totals = {},{},{}
    for name in names:
        era,mode,key = name.split("/")
        root = Path("records")/era
        meta = decode(read(root/"results.json"))
        require(digest(read(root/(mode+".zip")))==meta["archives"][mode],"archive")
        order,book,_ = receipts(root,mode,key)
        r,extra = diagnostic(order,book,21-meta["arms"][mode][key]["usage"]["tools"])
        rows[name] = r
        c = totals.setdefault("e234" if era=="e234" else "earlier",Counter())
        c.update(runs=1,eligible=int("stops" in r),stopped=int(bool(r.get("stops"))),
                 proposed=int(bool(extra)),operations=len(extra),
                 public_complete=int(any(t["full"] for t in r.get("steps",[]))))
        if extra:
            materials[name] = (order,book,extra)
    return dict(totals=totals,rows=rows),materials


def assess(materials,root):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for name,(order,book,extra) in materials.items():
        era,_,key = name.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(root/era/"exam",pins)[key+".exam.json"])
        before = outcomes(order,book["current"],cases)
        hits = [outcomes(order,t,cases) for t in extra]
        rows[name] = dict(total=sum(map(len,cases.values())),base=len(before),
                   steps=[None if h is None else dict(passed=len(h),gained=len(h-before),
                          lost=len(before-h)) for h in hits])
    return rows


if __name__=="__main__":
    report,materials = study()
    if sys.argv[1:]:
        pin,exams = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"changed diagnostic")
        report = assess(materials,exams)
    sys.stdout.buffer.write(encode(report))
