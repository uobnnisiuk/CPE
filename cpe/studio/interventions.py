"""Bounded interventions on an existing pair of linked drafts.

Generate text only. Every candidate must go back through the complete
workshop exercise. A match on a public example is local evidence.
"""
from difflib import SequenceMatcher
from itertools import chain

from ..plant import Halt
from .work import content


def edits(a, b):
    """Try insertion/deletion boundaries, then individual diff spans."""
    spans = []
    # Both inputs have already passed through the isolated parser. Limit
    # SequenceMatcher's quadratic case even on repetitive generated sources.
    if max(len(a), len(b)) > 256:
        return
    def clean(rows):
        return [s for s in rows if s.strip() and not s.lstrip().startswith("#")]

    for op, i, j, p, q in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if clean(a[i:j]) == clean(b[p:q]):
            continue
        spans.append((i,j,p,q))
        if op == "insert" and q-p > 1:
            yield i,i,p,p+1
            yield i,i,q-1,q
        elif op == "delete" and j-i > 1:
            yield i,i+1,p,p
            yield j-1,j,p,p
    yield from spans


def transfer(order, base, other, names):
    """Substitute definitions. Use either the original or donor dependencies."""
    api = [a["name"] for a in order["api"]]
    pool = {**base["units"], **{name:other["units"][name] for name in names}}
    layout = {**base["trace"]["calls"], **{k:other["trace"]["calls"][k] for k in names}}
    # Drop orphaned helpers. Undefined dependencies and cycles fail in XRI.
    used = set(api)
    for _ in range(len(pool)):
        used.update(chain.from_iterable(layout[k]["uses"] for k in tuple(used) if k in layout))
    return "\n".join(pool[k] for k in sorted(used) if k in pool)


def variants(order, base, other, targets):
    """Yield a subset and its complement. Line coordinates are zero-based half-open."""
    if not base["units"] or not other["units"]:
        return
    for key in targets:
        yield dict(unit=key, scope="function"), transfer(order,base,other,[key]), transfer(order,other,base,[key])
        def group(d):
            names = {key}
            for _ in range(len(d["units"])):
                names.update(chain.from_iterable(d["trace"]["calls"][k]["uses"] for k in tuple(names)))
            return sorted(names)
        left, right = group(base), group(other)
        if len(left)>1 or len(right)>1:
            yield (dict(unit=key,scope="dependencies",before=left,after=right),
                   transfer(order,base,other,right), transfer(order,other,base,left))
    for key in targets:
        a,b = [d["units"][key].splitlines(keepends=True) for d in (base,other)]
        for i,j,p,q in edits(a,b):
            def replace(d, rows):
                return "\n".join("".join(rows) if k==key else d["units"][k] for k in sorted(d["units"]))
            yield (dict(unit=key,scope="lines",before=[i,j],after=[p,q]),
                   replace(base,a[:i]+b[p:q]+a[j:]), replace(other,b[:p]+a[i:j]+b[q:]))


def interventions(order, base, other, gained):
    """Skip endpoints and duplicates. No evaluation outside the caller."""
    targets = sorted({r["name"] for r in other["trace"]["conditions"] if r["id"] in gained})
    texts = {base["text"],other["text"]}
    texts.update("\n".join(d["units"][k] for k in sorted(d["units"])).strip()+"\n"
                 for d in (base,other))
    for edit, add, remove in variants(order,base,other,targets):
        for direction, raw in (("apply",add),("remove",remove)):
            try:
                candidate = content(raw, order)
            except Halt as exc:
                if str(exc)!="unusable draft":
                    raise
                continue
            if candidate not in texts:
                texts.add(candidate)
                yield dict(edit=edit,direction=direction),candidate


def recover(cell, order, base, donor, put, integrate):
    """Use spare public exercises only. Preserve all remaining writes and final QA."""
    from itertools import islice
    from .session import allowance

    gains = donor["added"]
    left = allowance(cell)
    count = min(14, left["tools"] - left["calls"])
    if count <= 0 or not donor["units"] or not base["units"]:
        return
    if any(r["result"]=="unobserved" for d in (base,donor) for r in d["trace"]["conditions"]):
        return
    for edit, text in islice(interventions(order,base,donor,gains),count):
        ref = put("intervention",dict(base=base["candidate"],donor=donor["candidate"],
                  recover=gains,**edit),base["decision"],donor["decision"])
        candidate = integrate(text, "partial", parent=ref, recover=gains)
        if candidate["selected"]==candidate["number"]:
            break


def omissions(order, draft):
    """A single conditional or loop update may be spurious. Replay without it."""
    import ast

    # As in edits.moves, inspect bounded text only. Require an XRI layout first.
    if not draft["units"] or len(draft["text"].encode())>8192:
        return
    failed = {r["name"] for r in draft["trace"]["conditions"] if r["result"]!="passed"}
    calls = draft["trace"]["calls"]
    for _ in range(len(calls)):
        failed.update(chain.from_iterable(calls[k]["uses"] for k in tuple(failed) if k in calls))
    try:
        tree = ast.parse(draft["text"])
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return
    data = draft["text"].encode().splitlines(keepends=True)
    for func in tree.body:
        if not isinstance(func, ast.FunctionDef) or func.name not in failed:
            continue
        for node in sorted(ast.walk(func),key=lambda n:-getattr(n,"col_offset",0)):
            if not isinstance(node,(ast.If,ast.While,ast.For)):
                continue
            for op in node.body+node.orelse:
                if not isinstance(op,(ast.Assign,ast.AugAssign,ast.Expr)):
                    continue
                i,j = op.lineno-1,op.end_lineno-1
                lines = data[:i]+[data[i][:op.col_offset]+b"pass"+data[j][op.end_col_offset:]]+data[j+1:]
                try:
                    text = content(b"".join(lines).decode(),order)
                except Halt as exc:
                    if str(exc)!="unusable draft":
                        raise
                    continue
                yield dict(unit=func.name,line=i+1,column=op.col_offset),text


def omit(cell, order, live, subject, left, put, integrate):
    """Spend at most a share of surplus tools on this independent proposal."""
    from itertools import islice
    from .session import allowance

    if (live["screen"]["verdict"]=="Pass" or subject["repeat"] or
            any(r["result"]=="unobserved" for r in subject["trace"]["conditions"])):
        return
    count = max(0, (allowance(cell)["tools"]-left)//(left+1))
    for edit,text in islice(omissions(order,subject),count):
        if text==live["text"]:
            continue
        ref = put("omission",dict(active=live["candidate"],source=subject["candidate"],**edit),
                  live["decision"],subject["decision"])
        trial = integrate(text,"omission",parent=ref)
        if trial["selected"]==trial["number"]:
            break
