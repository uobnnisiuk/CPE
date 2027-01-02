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


def _reachable(order, layout):
    """Keep all public roots and their static dependencies, including untried branches."""
    used = {a["name"] for a in order["api"]}
    for _ in range(len(layout)):
        used.update(chain.from_iterable(layout[k]["uses"] for k in tuple(used) if k in layout))
    return used


def transfer(order, base, other, names):
    """Substitute definitions. Use either the original or donor dependencies."""
    pool = {**base["units"], **{name:other["units"][name] for name in names}}
    layout = {**base["trace"]["calls"], **{k:other["trace"]["calls"][k] for k in names}}
    # Drop orphaned helpers. Undefined dependencies and cycles fail in XRI.
    used = _reachable(order, layout)
    return "\n".join(pool[k] for k in sorted(used) if k in pool)


def trim_unused(order, text, screen):
    """Propose the reachable definitions after an isolated DAG rejection.

    The caller supplies the trusted exercise result for this exact order and
    text, then must exercise the returned source as a new candidate.
    """
    if (order.get("kind") != "library" or order.get("linkage") != "dag/1" or
            screen != dict(verdict="Fail", checked=0, errors=["ValueError unused helper"])):
        return None

    # linked_contract emits this error only AFTER allowlisting all definitions
    # and checking the entire public call graph, but returns no layout on failure.
    import ast
    from ..generative.worker import HELPERS

    data = text.encode()
    if len(data) > 16001:  # work.content adds one terminal newline
        return None
    try:
        functions = ast.parse(text).body
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return None
    api = {a["name"] for a in order["api"]}
    if not api or not all(isinstance(f, ast.FunctionDef) for f in functions):
        return None
    names = {f.name for f in functions}
    if len(names) != len(functions) or not api < names or not (names - api) <= HELPERS:
        return None

    layout = {}
    for f in functions:
        uses = {c.func.id for c in ast.walk(f) if isinstance(c, ast.Call)
                and isinstance(c.func, ast.Name) and c.func.id in names}
        layout[f.name] = dict(uses=uses)
    used = _reachable(order, layout)
    if not used < names:
        return None
    # Remove only the orphan spans. Keep order, comments and physical line
    # endings, even when source contains other Unicode line separators.
    lines = data.splitlines(keepends=True)
    for f in reversed(functions):
        if f.name not in used:
            del lines[f.lineno-1:f.end_lineno]
    return b"".join(lines).decode()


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


def focus(order,draft):
    """One observed, failing report whose replacement cannot affect a public sibling."""
    from . import branching, pool, salvage
    api = {a["name"] for a in order["api"]}
    if len(api)<2 or not salvage.observed(draft) or draft["screen"]["verdict"]!="Fail":
        return
    missing = api-pool.complete(draft)
    if len(missing)!=1 or not missing<=draft["units"].keys():
        return
    name, = missing
    if (set(branching.consequences(draft["trace"]["calls"],[name])) & api)==missing:
        return name


def discrepancy(order,draft,name):
    """Recover only short, round-trippable measurements from a complete public run."""
    import ast
    from ..generative.worker import short,exact
    tests = next(a["tests"] for a in order["api"] if a["name"]==name)
    evidence = []
    for r in draft["trace"]["conditions"]:
        if r["name"]!=name or r["result"]=="passed":
            continue
        test = tests[r["case"]-1]
        y = test["expected"]
        prefix = f'{name} args={short(test["args"])} expected={short(y)} actual='
        raw = r["result"]
        if not isinstance(y,list) or not raw.startswith(prefix) or len(raw)-len(prefix)>=140:
            return
        try:
            xs = ast.literal_eval(raw[len(prefix):])
        except (ValueError,SyntaxError,RecursionError,OverflowError,TypeError):
            return
        if (type(xs) is not list or any(type(v) not in (int,str,bool) for v in xs)
                or prefix+short(xs)!=raw or exact(y,xs) or len(xs)<len(y)):
            return
        if len(xs)>len(y):
            stream = iter(xs)
            if not all(any(exact(v,x) for x in stream) for v in y):
                return
        evidence.append(len(xs)-len(y))
    if len(evidence)>=2:
        if all(evidence):
            return "surplus"
        if not any(evidence):
            return "values"


def reductions(order,draft,name):
    """Bounded counterfactuals at writes feeding the public result. No execution here."""
    import ast
    if focus(order,draft)!=name or not name:
        return
    kind = discrepancy(order,draft,name)
    body = draft["units"][name]
    if not kind or len(body.encode())>4096:
        return
    try:
        fn, = ast.parse(body).body
        if not isinstance(fn,ast.FunctionDef) or not isinstance(fn.body[-1],ast.Return):
            return
        output = fn.body[-1].value
        buffer = output.id if isinstance(output,ast.Name) else None
        nodes = list(ast.walk(fn))
        if len(nodes)>300:
            return
        roots = [output] if isinstance(output,ast.ListComp) else []
        proposals = []
        for node in nodes:
            if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
                if node.targets[0].id==buffer:
                    if isinstance(node.value,ast.List) and node.value.elts and kind=="surplus":
                        proposals.append((node.value,"[]"))
                    if isinstance(node.value,ast.ListComp):
                        roots.append(node.value)
            if not (isinstance(node,ast.Expr) and isinstance(node.value,ast.Call)):
                continue
            f = node.value.func
            if not (isinstance(f,ast.Attribute) and isinstance(f.value,ast.Name)
                    and f.value.id==buffer and f.attr in ("append","extend")):
                continue
            if kind=="surplus":
                proposals.append((node,"pass"))
            elif f.attr=="append" and len(node.value.args)==1:
                roots.append(node.value.args[0])
        if kind=="values":
            for term in roots:
                expr = term.elt if isinstance(term,ast.ListComp) else term
                # Test existing nonconstant operands, simplest first. Keep all data names.
                def reads(e):
                    return {v.id for v in ast.walk(e) if isinstance(v,ast.Name)}-{
                        v.func.id for v in ast.walk(e) if isinstance(v,ast.Call) and isinstance(v.func,ast.Name)}
                original = reads(expr)
                if not original:
                    continue
                parts = {ast.unparse(e) for e in ast.walk(expr) if e is not expr and
                         isinstance(e,(ast.BinOp,ast.Subscript,ast.UnaryOp,ast.Call)) and reads(e)==original}
                for part in sorted(parts,key=lambda s:(len(s),s)):
                    proposals.append((expr,part))
        lines = body.encode().split(b"\n")
        seen = set()
        for site,change in proposals:
            if site.lineno!=site.end_lineno:
                continue
            i = site.lineno-1
            line = lines[i][:site.col_offset]+change.encode()+lines[i][site.end_col_offset:]
            raw = b"\n".join(lines[:i]+[line]+lines[i+1:]).decode()
            if raw==body or raw in seen or "<|" in raw:
                continue
            seen.add(raw)
            yield dict(kind=kind,line=i+1,column=site.col_offset,change=change),raw
            if len(seen)>=3:
                return
    except (ValueError,SyntaxError,RecursionError,OverflowError,TypeError):
        return


def challenge(cell,order,draft,room,put,dispatch,integrate):
    """Observe the whole product with one contribution removed, at most once per run."""
    from . import reinvest, session, workshop
    from .work import CHECK
    from ..plant import version
    name = focus(order,draft)
    pending = session.allowance(cell)["calls"]
    if not name or not pending or room()<=pending:
        return False
    observed = False
    for edit,body in reductions(order,draft,name):
        if not reinvest.fits(cell,[1600]*pending,pending+2):
            break
        try:
            unit = content(body,order)
            text = content(workshop.combine(draft,name,unit),order)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            observed = True
            put("discard",dict(reason=str(exc),edit=edit),draft["decision"],draft["sources"][name])
            continue
        screen = dispatch("intervention-check","L1",lambda:cell.tool("L1",CHECK,order,text),text)
        observed = True
        proof = put("counterfactual",dict(active=draft["number"],target=name,edit=edit,
                    origin=version(draft["text"]),product=text,screen=screen,reserved=pending),
                    draft["decision"],draft["sources"][name])
        if screen["verdict"]=="Pass":
            integrate(unit,"ablation",name,parent=proof)
            break
    return observed


def unresolved(order,draft,history):
    """A local change failed to remove a specific observed disagreement.

    A repeated symptom motivates trying an independent design. It does not
    establish an internal cause. Keep enough evidence to replay the decision.
    """
    name = focus(order,draft)
    if not name:
        return
    from ..generative.worker import short
    tests = next(a["tests"] for a in order["api"] if a["name"]==name)
    def errors(item):
        observed = {}
        for r in item["trace"]["conditions"]:
            if r["name"]!=name:
                continue
            test = tests[r["case"]-1]
            prefix = f'{name} args={short(test["args"])} expected={short(test["expected"])} actual='
            raw = r["result"]
            if raw.startswith(prefix) and 0<len(raw)-len(prefix)<140:
                observed[r["id"]] = raw
        return observed
    current = errors(draft)
    for other in reversed(history):
        if other["plan"]!=dict(route="isolateunit",target=name) or not other["base"]:
            continue
        before = history[other["base"]-1]
        if focus(order,before)!=name or focus(order,other)!=name:
            continue
        if other["added"] or set(before["trace"]["passed"])!=set(draft["trace"]["passed"]):
            continue
        overlap = current.items() & errors(other).items() & errors(before).items()
        if overlap:
            return dict(active=draft["number"],target=name,base=before["number"],
                        tried=other["number"],persistent=sorted(i for i,_ in overlap))


def coupled(order,drafts):
    """Test a supplier and a consumer that changed together. No score ranking."""
    from . import salvage
    new = drafts[-1]
    if not salvage.observed(new) or new["screen"]["verdict"]!="Fail":
        return
    old = next((d for d in reversed(drafts[:-1]) if salvage.observed(d)
                and d["units"]!=new["units"]),None)
    if not old or old["units"].keys()!=new["units"].keys():
        return
    changed = {k for k,v in old["units"].items() if new["units"][k]!=v}
    if len(changed)!=2:
        return
    for name in sorted(changed):
        provider, = changed-{name}
        if not all(provider in d["trace"]["calls"][name]["uses"] for d in (old,new)):
            continue
        failed = [r["id"] for r in new["trace"]["conditions"] if r["name"]==name
                  and r["result"]!="passed" and r["id"] not in old["trace"]["passed"]]
        if not failed:
            continue
        try:
            texts = [content(transfer(order,old,new,[k]),order) for k in (provider,name)]
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            return
        plan = dict(first=old["number"],second=new["number"],consumer=name,supplier=provider,
                    failures=failed)
        return plan,texts


def cross(cell,order,drafts,put,dispatch,integrate,limit):
    """Complete at most one four-way comparison. Preserve the ordinary calls."""
    from . import reinvest, session
    from .work import CHECK
    remaining = session.allowance(cell)["calls"]
    if len(drafts)+remaining>=limit or not reinvest.fits(cell,[1600]*remaining,remaining+3):
        return False
    choice = coupled(order,drafts)
    if not choice:
        return False
    plan,texts = choice
    rows = []
    for text in texts:
        cached = next((d for d in drafts if d["text"]==text),None)
        check = cached["screen"] if cached else dispatch(
            "intervention-check","L1",lambda:cell.tool("L1",CHECK,order,text),text)
        rows.append(dict(product=text,screen=check,cached=cached and cached["number"]))
    proof = put("crossing",dict(plan,checks=rows,reserved=remaining),
                drafts[plan["first"]-1]["decision"],drafts[-1]["decision"])
    passes = [r for r in rows if r["screen"]["verdict"]=="Pass"]
    if len(passes)==1:
        integrate(passes[0]["product"],"crossed",parent=proof)
    return True


def before_write(body):
    """A separate observation version. Stop on first arrival at the last
    textual update of the returned list. This is not a claim about causality.
    """
    import ast
    try:
        fn, = ast.parse(body).body
        last = fn.body[-1]
        if not isinstance(last,ast.Return) or not isinstance(last.value,ast.Name):
            return
        out = last.value.id
        def update(s):
            if isinstance(s,ast.AugAssign) and isinstance(s.target,ast.Subscript):
                target = s.target.value
            elif isinstance(s,ast.Expr) and isinstance(s.value,ast.Call):
                f = s.value.func
                if not isinstance(f,ast.Attribute) or f.attr not in ("append","extend"):
                    return False
                target = f.value
            else:
                return False
            return isinstance(target,ast.Name) and target.id==out
        line,col = max((s.lineno,s.col_offset) for s in ast.walk(fn) if update(s))
        # Only lexically nearby assignments. Values may be unbound, in which
        # case the isolated probe has no result and supplies no such evidence.
        writes = sorted(((v.lineno,v.col_offset,v.id) for v in ast.walk(fn)
                         if isinstance(v,ast.Name) and isinstance(v.ctx,ast.Store)
                         and v.lineno<line and v.id not in (out,"xs")),reverse=True)
        names = list(dict.fromkeys(v for _,_,v in writes))[:5]
        lines = body.split("\n")
        origin = lines[line-1]
        pad = origin[:len(origin)-len(origin.lstrip(" \t"))]
        if col!=len(pad) or not names or not pad or any(not k.isascii() for k in names):
            return
        text = "return ["+str(line)+", {"+", ".join(repr(k)+": "+k for k in names)+"}]"
        lines.insert(line-1,pad+text)
        return line,names,"\n".join(lines)
    except (ValueError,TypeError,AttributeError,IndexError,RecursionError,SyntaxError,OverflowError):
        return


def occasion(order,d,name):
    from . import branching,construct
    if (d["plan"]["route"]!="assemble" or len(order["api"])!=2 or focus(order,d)!=name
            or len(d["units"])!=2 or any(r["uses"] for r in d["trace"]["calls"].values())):
        return
    failed,passed = [],[]
    for row in d["trace"]["conditions"]:
        if row["name"]==name:
            if row["result"]=="passed":
                passed.append(row["case"])
            elif " actual=" in row["result"] and not row["result"].endswith(" actual=None"):
                failed.append(row["case"])
    if not failed or not passed:
        return
    msg = construct.repair(order,d,name)
    probe = before_write(d["units"][name])
    if msg and probe:
        msg["schema"]["properties"] = dict(reason=dict(type="string"),**msg["schema"]["properties"])
        msg["schema"]["required"].insert(0,"reason")
        msg["text"] = branching.stable_request(order,"editduty",msg["text"]+
            "\nIn reason, identify the required distinction and where the existing computation "
            "last keeps, loses or ignores it (35 words max). Use what is already available. "
            "If a decision is missing, implement it. Make the smallest sufficient change.")
        if len(msg["text"].encode())<=5300:
            return msg,probe,[failed[0],passed[0]]


def reading(cell,order,d,name,put,observe,previous):
    from ..plant import version
    from . import instruments as io, reinvest,session
    option = occasion(order,d,name)
    pending = session.allowance(cell)["calls"]
    if not option or not reinvest.fits(cell,[1600]*pending,pending+2):
        return None,previous
    msg,(line,names,body),indices = option
    if hasattr(cell,"before_use"):
        cell.before_use([d])
    refs,rows = [],[]
    if cell.style=="sampleduty":
        tests = next(a["tests"] for a in order["api"] if a["name"]==name)
        for i in indices:
            value,ref = observe({"sample.py":body},name,tests[i-1]["args"][0],private=True)
            refs.append(ref)
            sample = value.get("value")
            if (value.get("ok") and type(sample) is list and len(sample)==2 and sample[0]==line
                    and type(sample[1]) is dict and set(sample[1])==set(names)):
                rows.append(dict(case=i,values=sample[1]))
        extra = ("\nSampled locals immediately BEFORE the first visit to line "+str(line)+
                 " on each indicated public case (1-based). These are partial observations, "
                 "not verified answers or necessarily the first mistake. Data: "+io.compact(rows))
        if not rows or len((msg["text"]+extra).encode())>6100:
            rows = []
        else:
            msg["text"] += extra.replace("<|","< |")
    ref = put("read-use",dict(target=name,at=line,requested=indices if refs else [],supplied=rows,
              message=version(msg)),d["decision"],d["sources"][name],*refs)
    return msg,ref
