"""Research only. Re-evaluate an existing calculation under different input scopes.

A fit is evidence on the public examples, never permission to release. No supplied
expression is evaluated here. Programs are data for the existing workbench.
"""
import ast
from collections import Counter

from ..plant import version
from . import blocks, bridge, lab_worker, workshop


def coordinates(source):
    """Reconsider both roles of integer fields already separated in this draft."""
    try:
        nodes = list(ast.walk(ast.parse(source)))
    except (ValueError, SyntaxError, OverflowError, RecursionError):
        return
    bases = sorted({n.right.value for n in nodes if isinstance(n,ast.BinOp)
                    and isinstance(n.op,(ast.Mod,ast.FloorDiv)) and isinstance(n.right,ast.Constant)
                    and type(n.right.value) is int and 2<=n.right.value<=1000})
    for b in bases[:2]:
        rem,div = (f"x % {b}",lambda x,b=b:x%b),(f"x // {b}",lambda x,b=b:x//b)
        yield rem,div
        yield div,rem
    if any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="abs"
           for n in nodes):
        yield ("abs(x)",abs),("int(x < 0)",lambda x:int(x<0))


def source(order,d):
    if (not d["units"] or len(order["api"])!=2 or d["screen"]["verdict"]=="Pass"
            or len(d["text"].encode())>6000):
        return
    names = [a["name"] for a in order["api"]]
    jobs = []
    for a,b in (names,names[::-1]):
        if not any(r["name"]==a and r["result"]!="passed" for r in d["trace"]["conditions"]):
            continue
        job = bridge.aligned(order,a,b)
        if (not job or not 3<=len(job["examples"])<=5
                or any(len(e["xs"])>24 for e in job["examples"])):
            continue
        rows = job["examples"]
        if (not all(abs(x)<=1000000 for e in rows for x in e["xs"]+e["history"])
                or len({tuple(e["xs"]) for e in rows})!=len(rows)
                or not any(len(e["history"])>len(e["needed"]) for e in rows)):
            continue
        if d["trace"]["calls"][a]["uses"]:
            continue
        jobs.append(job)
    if len(jobs)==1:
        return jobs[0]


def occurrence(rows):
    """A possible projection by occurrence rank. Do not assume a sentinel or rank."""
    def matches(group):
        answers = set()
        symbols = {x for r in group for x in r["history"]}
        wanted = {x for r in group for x in r["needed"]}
        if not wanted or not wanted<=symbols:
            return answers
        for drop in [None,*sorted(symbols-wanted)]:
            for rank in range(1,1+max(len(r["history"]) for r in group)):
                for r in group:
                    counts,seen = Counter(),[]
                    for x in r["history"]:
                        counts[x] += 1
                        if x!=drop and counts[x]==rank:
                            seen.append(x)
                    if seen!=r["needed"]:
                        break
                else:
                    answers.add((drop,rank))
        return answers
    if sum(bool(e["needed"]) for e in rows)<2:
        return
    options = matches(rows)
    if len(options)!=1 or matches([dict(r,history=r["xs"]) for r in rows]):
        return
    if sum(matches(rows[:i]+rows[i+1:])==options for i in range(len(rows)))<2:
        return
    drop,rank = options.pop()
    return dict(drop=drop,rank=rank)


def receiver(job,rule):
    skip = "" if rule["drop"] is None else f'        if value == {rule["drop"]}: continue\n'
    return (f'def {job["target"]}(xs):\n    out = []\n    counts = {{}}\n'
            f'    for value in {job["provider"]}(xs):\n'+skip+
            '        counts[value] = counts.get(value, 0) + 1\n'
            f'        if counts[value] == {rule["rank"]}: out.append(value)\n'
            '    return out\n')


def cuts(rows,key,action):
    """Infer a reporting boundary only if non-default outputs require the same action."""
    pairs = [(x,y) for e in rows for x,y in zip(e["xs"],e["history"],strict=True)]
    common = Counter(y for _,y in pairs).most_common(2)
    if len(common)!=2 or common[0][1]<=common[1][1]:
        return
    default = common[0][0]
    positive = [(x,y) for x,y in pairs if y!=default]
    events = {action(x) for x,_ in positive}
    if len(events)!=1 or len({key(x) for x,_ in positive})<2:
        return
    boundary, = events
    if not any(action(x)==boundary and y==default for x,y in pairs):
        return
    return default,boundary


def grouped(name,calc,expr):
    return (f"def {name}(xs):\n    groups = {{}}\n    out = [0] * len(xs)\n"
            f"    for i, x in enumerate(xs):\n        groups.setdefault({expr}, []).append(i)\n"
            "    for ids in groups.values():\n"
            f"        values = {calc}([xs[i] for i in ids])\n"
            "        if len(values) != len(ids): return []\n"
            "        for i, value in zip(ids, values): out[i] = value\n    return out\n")


def segments(name,calc,k,a,boundary,default,reduce=None):
    # In the measuring version expose the black-box result, not an expected value.
    emit = reduce or "part"
    return (f"def {name}(xs):\n    groups = {{}}\n    out = []\n"
            f"    for x in xs:\n        key = {k}\n        group = groups.setdefault(key, [])\n"
            f"        if {a} == {boundary}:\n            part = {calc}(group)\n"
            f"            out.append({emit})\n            groups[key] = []\n"
            f"        else:\n            group.append(x)\n            out.append({default})\n"
            "    return out\n")


def reduction(rows,values,key,action,boundary,default):
    samples = []
    for row,vs in zip(rows,values,strict=True):
        groups = {}
        for x,y,v in zip(row["xs"],row["history"],vs,strict=True):
            group = groups.setdefault(key(x),[])
            if action(x)==boundary:
                if type(v) is not list or any(type(j) is not int or abs(j)>1000000 for j in v):
                    return
                samples.append((key(x),x,y,v,group))
                groups[key(x)] = []
            else:
                group.append(x)
    # Demand a contrast to testing raw input presence and to an unconditional response.
    if not (any(p and not v for _,_,_,v,p in samples)
            and any(v for _,_,_,v,_ in samples)):
        return
    choices = {"len(part)":lambda k,x,p:len(p),"sum(part)":lambda k,x,p:sum(p),
               "int(bool(part))":lambda k,x,p:int(bool(p)),
               f"key if part else {default}":lambda k,x,p:k if p else default,
               f"x if part else {default}":lambda k,x,p:x if p else default}
    fits = [expr for expr,op in choices.items()
            if all(op(k,x,v)==y for k,x,y,v,_ in samples)
            and not all(op(k,x,p)==y for k,x,y,_,p in samples)]
    if len(fits)==1:
        return fits[0]


def explore(job,d,measure):
    """At most two candidate partitions. Consume only complete, repeated observations."""
    name = job["provider"]
    rows = job["examples"]
    old = d["units"][name]
    saved = blocks.keep_body(old,name,d["units"])
    if not saved:
        return [],[]
    calc,helper = saved
    attempts,found = [],[]
    for (k,key),(a,action) in coordinates(old):
        if not any(1<len({key(x) for x in r["xs"]})<len(r["xs"]) for r in rows):
            continue
        if len(attempts)>=2:
            break
        detail = dict(owner=k,field=a)
        attempts.append(detail)
        def run(code):
            data = []
            for e in rows:
                resp = measure(helper+"\n"+code,name,e["xs"])
                if type(resp) is not list or len(resp)!=len(e["xs"]):
                    return
                data.append(resp)
            return data
        body = grouped(name,calc,k)
        observed = run(body)
        detail["split"] = observed
        if observed is not None and version(observed)==version([r["history"] for r in rows]):
            found.append((dict(owner=k,mode="split"),helper+"\n"+body))
            continue
        shape = cuts(rows,key,action)
        if shape:
            default,boundary = shape
            config = name,calc,k,a,boundary,default
            values = run(segments(*config))
            detail.update(boundary=boundary,default=default,observed=values)
            op = values and reduction(rows,values,key,action,boundary,default)
            if op:
                edit = dict(owner=k,mode="segment",action=a,boundary=boundary,default=default,reduce=op)
                found.append((edit,helper+"\n"+segments(*config,op)))
    return attempts,found


def proposals(job,d,body,rule):
    name,target = job["provider"],job["target"]
    if body:
        yield "provider",workshop.combine(d,name,body)
    if rule:
        code = receiver(job,rule)
        yield "consumer",workshop.combine(d,target,code)
        if body:
            yield "combined",workshop.combine(dict(units=dict(d["units"],**{name:body})),target,code)


def vary(job,d,edit,rule,product,measure):
    """Compare complete outcomes. The projected relation is a hypothesis only."""
    # Only attribute a change to rewiring when the old consumer is independent.
    if d["trace"]["calls"][job["target"]]["uses"]:
        return
    old = d["text"]
    if edit["mode"]!="segment" or rule.get("rank",1)<2 or rule["drop"]!=edit["default"]:
        return
    rows = job["examples"]
    name = job["target"]
    key,action = next((fn,g) for (k,fn),(a,g) in coordinates(d["units"][job["provider"]])
                      if k==edit["owner"] and a==edit["action"])
    if not all(y in (rule["drop"],key(x)) for r in rows
               for x,y in zip(r["xs"],r["history"],strict=True)):
        return
    for row in sorted(rows,key=lambda r:len(r["xs"])):
        xs = row["xs"]
        if not row["needed"] or not 2<=len(xs)<max(len(r["xs"]) for r in rows):
            continue
        if len({key(x) for x in xs})!=1 or action(xs[0])==edit["boundary"]:
            continue
        foreign = sorted({x for r in rows for x in r["xs"] if key(x)!=key(xs[0])
                          and action(x)==edit["boundary"]})
        if not foreign:
            continue
        # Contrast an early state change from a different subject. Include the
        # suffix that leads to a real downstream report on the original input.
        other = xs[:1]+foreign[:1]+xs[1:]
        current = measure(old,name,xs)
        if version(current)!=version(row["needed"]):
            continue
        contrast = measure(old,name,other)
        replacement = measure(product,name,other)
        if all(type(v) is list and all(type(x) is int for x in v) for v in (contrast,replacement)):
            return dict(xs=xs,altered=other,original=current,observed=contrast,proposal=replacement,
                        conflict=contrast!=current and replacement==current)


def decide(order,d,job,measure):
    attempts,options = explore(job,d,measure)
    detail = dict(provider=job["provider"],target=job["target"],aligned=version(job["examples"]),
                  tests=attempts,matches=[e for e,_ in options],choice="hold")
    if len(options)!=1:
        return detail,None
    edit,body = options[0]
    rule = occurrence(job["examples"])
    choices = dict(proposals(job,d,body,rule))
    name = job["target"]
    broken = any(r["result"]!="passed" and r["name"]==name for r in d["trace"]["conditions"])
    detail["receiver"] = rule
    use = bool(rule and broken)
    if rule and not broken:
        witness = vary(job,d,edit,rule,choices["combined"],measure)
        detail["challenge"] = witness
        # A synthetic input can motivate trying a different linkage. It is
        # never used as a new test or permission to override the original gate.
        use = bool(witness and witness["conflict"])
    detail["choice"] = "combined" if use else "provider"
    return detail,choices[detail["choice"]]


def try_scope(order,d,prior,put,observe,integrate):
    job = source(order,d)
    if not job:
        return
    name = job["provider"]
    if not next(coordinates(d["units"][name]),None):
        return
    refs = []
    limit = False
    def measure(text,entry,xs):
        nonlocal limit
        files = {"product.py":text}
        if len(refs)>=12 or not lab_worker.valid(files,entry,xs):
            limit = True
            return
        result,ref = observe(files,entry,xs,private=True)
        refs.append(ref)
        if result.get("ok"):
            return result.get("value")

    info,body = decide(order,d,job,measure)
    if limit or body and len(body.encode())>12000:
        body = None
        info["choice"] = "limit"
    # If no safe substitution emerged, a failed per-item report may still
    # deserve a local repair before a dependent projection is attempted.
    rank = occurrence(job["examples"])
    redirect = bool(rank and prior!=name and info["tests"])
    ref = put("scope-test",dict(base=d["number"],prior=prior,measurements=refs,
              product=version(body) if body else None,fallback_target=name if redirect else None,rank=rank,**info),
              d["candidate"],d["sources"][name],*refs)
    if body:
        proposal = integrate(body,"salvage",parent=ref)
        if proposal["selected"]==proposal["number"]:
            return True,None
    return False,name if redirect else None
