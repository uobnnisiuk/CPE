"""Propose a change of reporting unit. Do not infer missing or shortened measurements."""
import ast
import json

from ..generative.worker import HELPERS, short
from ..plant import version
from . import bridge, construct

REDUCERS = {
    "part[0]":lambda x:x[0], "part[-1]":lambda x:x[-1],
    "min(part)":min, "max(part)":max, "sum(part)":sum,
    "max(part)-min(part)":lambda x:max(x)-min(x),
    "part[-1]-part[0]":lambda x:x[-1]-x[0],
}


def width(cases):
    counts = [(len(t["args"][0]),len(t["expected"])) for t in cases]
    if sum(n>0 for n,_ in counts)<2 or max(m for _,m in counts)<2:
        return
    choices = [w for w in range(2,max(n for n,_ in counts)+1)
               if all((n+w-1)//w==m for n,m in counts)]
    return choices[0] if len(choices)==1 else None


def existing(cases,name,trace):
    reports = [r for r in trace["conditions"] if r["name"]==name]
    measured = []
    for i,(t,r) in enumerate(zip(cases,reports,strict=True),1):
        text = r["result"]
        actual = t["expected"]
        if text!="passed":
            head = f'{name} args={short(t["args"])} expected={short(actual)} actual='
            if not text.startswith(head) or len(text)-len(head)>=140:
                return
            try:
                actual = json.loads(text[len(head):])
            except (ValueError,RecursionError):
                return
            if head+short(actual)!=text:
                return
        if (r["case"]!=i or type(actual) is not list or len(actual)!=len(t["args"][0])
                or any(type(x) is not int for x in actual)):
            return
        measured.append(actual)
    return measured


def keep_body(code,name,units):
    # Preserve the full implementation as a private DAG node, with a single edit to its name.
    try:
        tree = ast.parse(code)
    except (ValueError,RecursionError,OverflowError,SyntaxError):
        return
    if (len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef)
            or tree.body[0].name!=name or not code.startswith("def "+name+"(")):
        return
    reserved = {n.id for n in ast.walk(tree) if isinstance(n,ast.Name)}
    free = sorted(HELPERS-set(units)-reserved)
    if free:
        return free[0],code.replace("def "+name+"(","def "+free[0]+"(",1)


def propose(order,d):
    from .workshop import combine
    task = construct.frontier(order,d)
    if not task or len(d["text"].encode())>8192 or {"feed","part","i","out"} & d["units"].keys():
        return
    target = task[0]
    cases = next(a["tests"] for a in order["api"] if a["name"]==target)
    if any(type(x) is not list or any(type(v) is not int for v in x)
           for t in cases for x in (t["expected"],t["args"][0])):
        return
    size = width(cases)
    if not size:
        return
    feeds = []
    original = existing(cases,target,d["trace"])
    if original:
        kept = keep_body(d["units"][target],target,d["units"])
        if kept:
            feeds.append((*kept,original))
    job = bridge.opportunity(order,d)
    if job and job["target"]==target:
        feeds.append((job["provider"],"",[t["history"] for t in job["examples"]]))
    for name,helper,rows in feeds:
        matches = [expr for expr,fn in REDUCERS.items()
                   if all([fn(row[i:i+size]) for i in range(0,len(row),size)]==t["expected"]
                          for row,t in zip(rows,cases,strict=True))]
        if len(matches)!=1:
            continue
        expr, = matches
        body = (helper+f"def {target}(xs):\n    feed = {name}(xs)\n"
                f"    out = []\n    for i in range(0,len(feed),{size}):\n"
                f"        part = feed[i:i+{size}]\n        out.append({expr})\n    return out\n")
        edit = dict(kind="block",provider=name,target=target,retained=bool(helper),
                    width=size,reduce=expr,observed=version(rows))
        yield edit,combine(d,target,body)
