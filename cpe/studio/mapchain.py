"""Infer a possible data dependency, not a proof, from two public sequences.

The components are integer operations, not snippets to run. No identifiers,
conditions or executable trees from a draft enter the arithmetic search.
"""
import ast
from itertools import product
import operator
import re

from ..plant import Halt, version
from . import bridge, pool, prototypes, reinvest, salvage, session, workshop
from .work import content

SYMBOL = {ast.Add:"+",ast.Sub:"-",ast.Mult:"*",ast.Mod:"%",ast.FloorDiv:"//"}
OP = {"+":operator.add,"-":operator.sub,"*":operator.mul,"%":operator.mod,
      "//":operator.floordiv,"ceil":lambda a,b:-(-a//b)}
LIMIT = 48


def evidence(order,drafts):
    """Retain operations, their first witnesses and any generalization of operands."""
    terms = {}
    # Only original prose can complete a missing operand. Never harvest test outputs.
    docs = [order["request"],*order["files"].values(),*(a["purpose"] for a in order["api"])]
    numbers = sorted({int(s) for doc in docs for s in re.findall(r"\b[1-9][0-9]{0,3}\b",doc)})
    if len(numbers)>6:
        numbers = []
    for d in drafts:
        try:
            tree = ast.parse(d["text"])
        except (SyntaxError,ValueError,RecursionError,OverflowError):
            continue
        if len(list(ast.walk(tree)))>900:
            continue
        for f in tree.body:
            if not isinstance(f,ast.FunctionDef):
                continue
            for n in ast.walk(f):
                if not isinstance(n,ast.BinOp) or type(n.op) not in SYMBOL:
                    continue
                sign = SYMBOL[type(n.op)]
                def operand(t):
                    if type(t) is ast.Constant and type(t.value) is int and 1<=t.value<=9999:
                        return t.value
                    if any(type(x) is ast.Name for x in ast.walk(t)):
                        return "variable"
                a,b = operand(n.left),operand(n.right)
                if not a or not b or "variable" not in (a,b):
                    continue
                free = a==b
                for rhs in (["input"]+numbers if free else [a if type(a) is int else b]):
                    for symbol in (("//","ceil") if sign=="//" else (sign,)):
                        for reverse in ([False] if sign in ("+","*") else [False,True]):
                            key = symbol,rhs,reverse
                            changes = []
                            if symbol!=sign:
                                changes.append("rounding")
                            if free and rhs!="input":
                                changes.append("order literal")
                            elif not free and sign not in ("+","*") and reverse!=(type(a) is int):
                                changes.append("orientation")
                            proof = dict(step=d["number"],unit=f.name,line=n.lineno,
                                         operands=[a,sign,b],changes=changes)
                            if key not in terms or len(changes)<len(terms[key]["changes"]):
                                terms[key] = proof
                            if len(terms)>LIMIT:
                                return None
    return terms


def apply(op,original,current):
    symbol,rhs,reverse = op
    side = original if rhs=="input" else rhs
    a,b = (side,current) if reverse else (current,side)
    if b==0 and symbol in ("%","//","ceil"):
        return None
    v = OP[symbol](a,b)
    return v if abs(v)<=10**9 else None


def emit(chain):
    current = "value"
    for symbol,rhs,reverse in chain:
        side = "value" if rhs=="input" else str(rhs)
        a,b = (side,current) if reverse else (current,side)
        current = f"(-(-{a} // {b}))" if symbol=="ceil" else f"({a} {symbol} {b})"
    return current


def conflict(xs,ys):
    return prototypes.collision(dict(examples=[dict(expected=y) for y in ys]),dict(observed=xs))


def explain(rows,x,y,terms):
    """Find stable shortest chains, including competitors on each leave-one-out split."""
    points = [(i,a,b) for i,row in enumerate(rows)
              for a,b in zip(row[x],row[y],strict=True)]
    if len({p[1] for p in points})<3 or len({p[2] for p in points})<3:
        return dict(state="low variation")
    clash = conflict([p[1] for p in points],[p[2] for p in points])
    if clash:
        return dict(state="conflict",positions=clash)
    # A hypothesis invalid or wrong on two groups cannot win any of these splits.
    groups = range(len(rows))
    best = {i:[] for i in [-1,*groups]}
    tested = 0
    for length in range(3):
        for chain in product(terms,repeat=length):
            if chain and chain[0][1]=="input" and chain[0][0]!="*":
                continue
            tested += 1
            bad = -1
            for i,a,b in points:
                v = a
                for term in chain:
                    v = apply(term,a,v)
                    if v is None:
                        break
                if v!=b:
                    if bad not in (-1,i):
                        break
                    bad = i
            else:
                for j in (best if bad==-1 else [bad]):
                    found = best[j]
                    if not found or (len(found[0])==length and len(found)<2):
                        found.append(chain)
        if best[-1]:
            break
    if not best[-1]:
        return dict(state="absent",tested=tested)
    if len(best[-1])!=1:
        return dict(state="ambiguous",tested=tested)
    matches = [i+1 for i in groups if best[i]==best[-1]]
    chain, = best[-1]
    return dict(state="supported" if len(matches)>=2 else "unstable",tested=tested,
                omissions=matches,expression=emit(chain),
                components=[dict(op=list(k),source=terms[k]) for k in chain])


def aligned(order):
    if len(order["api"])!=2:
        return
    a,b = [x["name"] for x in order["api"]]
    if "value" in (a,b):
        return
    jobs = [bridge.aligned(order,p,q) for p,q in ((a,b),(b,a))]
    for job in jobs:
        if not job:
            return
        rows = job["examples"]
        if not (3<=len(rows)<=8 and len({tuple(r["xs"]) for r in rows})==len(rows)
                and all(r["xs"] and len(r["needed"])==len(r["xs"]) for r in rows)
                and sum(len(r["xs"]) for r in rows)<=64
                and len({v for r in rows for v in r["xs"]})>=6
                and all(abs(v)<=10**6 for r in rows for k in ("xs","history","needed") for v in r[k])):
            return
    return jobs


def plan(order,base,drafts,jobs):
    terms = evidence(order,drafts)
    if not terms:
        return dict(decision="overflow" if terms is None else "no components"),None
    ready = pool.complete(base)
    log = dict(terms=len(terms),directions=[])
    answers = []
    for job in jobs:
        rows,p,q = job["examples"],job["provider"],job["target"]
        edge = explain(rows,"history","needed",terms)
        attempt = dict(provider=p,target=q,alignment=version(rows),consumer=edge)
        log["directions"].append(attempt)
        if q in ready or edge["state"]!="supported" or not edge["components"]:
            continue
        raw = attempt["alternative"] = explain(rows,"xs","needed",terms)
        if raw["state"]!="absent":
            continue
        body = f'def {q}(xs):\n    return [{edge["expression"]} for value in {p}(xs)]\n'
        if p in ready:
            # A complete provider remains byte-for-byte in its original closure.
            if q in salvage.closure(base,{p}):
                continue
            src = workshop.combine(base,q,body)
            attempt.update(retain=base["number"])
        else:
            upstream = attempt["producer"] = explain(rows,"xs","history",terms)
            if upstream["state"]!="supported":
                continue
            src = f'def {p}(xs):\n    return [{upstream["expression"]} for value in xs]\n\n'+body
        answers.append((attempt,src))
    if len(answers)!=1:
        return dict(log,decision="competing" if answers else "unresolved"),None
    edit,src = answers[0]
    try:
        text = content(src,order)
    except Halt as exc:
        if str(exc)!="unusable draft":
            raise
        return dict(log,decision="unusable"),None
    if any(d["text"]==text for d in drafts):
        return dict(log,decision="seen"),None
    return dict(log,decision="propose"),(edit,text)


def attempt(cell,order,drafts,current,put,integrate,limit):
    base = current()
    if (order.get("linkage")!="dag/1" or base["screen"]["verdict"]=="Pass"
            or not salvage.observed(base) or any(d["plan"]["route"]=="synthesis" for d in drafts)):
        return
    left = session.allowance(cell)["calls"]
    if len(drafts)+left>=limit or not reinvest.fits(cell,[1600]*left,1+left):
        return
    jobs = aligned(order)
    if not jobs:
        return
    log,choice = plan(order,base,drafts,jobs)
    history = dict(active=base["number"],inputs=[d["number"] for d in drafts])
    refs = [d["decision"] for d in drafts]
    ref = put("relation",dict(history,**log),*refs)
    if choice:
        edit,text = choice
        proof = put("synthesis",dict(history,product=version(text),edit=edit,reserved=left),ref,*refs)
        integrate(text,"synthesis",parent=proof)
