"""Closed-cohort diagnostic. The researcher supplies an additive offset hypothesis.
Fit the upstream interface only, keeping the original downstream call and its inputs.
"""
import ast
from pathlib import Path
import sys

from cpe.plant import encode,require,version
from cpe.studio import salvage,workshop
from study_outcome import receipts
from study_recovery230 import evaluate


def bounds(test,den):
    lo,hi = 0,den-1
    for x,y in zip(test["args"][0],test["expected"],strict=True):
        # y*d <= x+k < (y+1)*d
        lo = max(lo,y*den-x)
        hi = min(hi,(y+1)*den-x-1)
    return lo,hi


def try_change(d,order):
    if not salvage.observed(d) or d["screen"]["verdict"]=="Pass":
        return dict(stop="no open observed need"),None
    names = {a["name"]:a["tests"] for a in order["api"]}
    edges = [(p,q) for q in names for p in d["trace"]["calls"][q]["uses"] if p in names]
    if len(edges)!=1:
        return dict(stop="no single existing call"),None
    p,q = edges[0]
    denoms = {t.right.value for t in ast.walk(ast.parse(d["units"][p]))
              if type(t) is ast.BinOp and type(t.op) in (ast.FloorDiv,ast.Div,ast.Mod)
              and type(t.right) is ast.Constant and type(t.right.value) is int
              and 1<t.right.value<=9999}
    choices = []
    for den in sorted(denoms):
        groups = [bounds(test,den) for test in names[p]]
        lo,hi = max(a for a,b in groups),min(b for a,b in groups)
        if lo<=hi:
            choices.append((den,lo,hi,groups))
    if len(choices)!=1 or choices[0][1]!=choices[0][2]:
        return dict(stop="unidentified",choices=choices),None
    den,k,_,groups = choices[0]
    source = f"def {p}(xs):\n    return [(x + {k}) // {den} for x in xs]\n"
    text = workshop.combine(d,p,source)
    return dict(provider=p,consumer=q,denominator=den,bounds=groups,offset=k),text


def study():
    root = Path("records/e238")
    rows,versions,public = {},{},{}
    for b in "ab":
        for method in ("unit","alone"):
            mode = "base"+method+b
            order,book,_ = receipts(root,mode,"q1")
            steps = rows[mode] = []
            for d in book["attempts"]:
                r,text = try_change(d,order)
                steps.append(dict(r,draft=d["number"],retained=d["selected"]==d["number"],
                                  source=version(d["text"])))
                if text:
                    pin = version(text)
                    steps[-1]["product"] = pin
                    if pin not in versions:
                        result = evaluate(order,text)
                        require(salvage.observed(result) and
                                result["units"][r["consumer"]].strip()==d["units"][r["consumer"]].strip(),
                                "changed receiving code")
                        public[pin] = dict(passed=result["trace"]["passed"],text=text)
                        versions[pin] = text
    return dict(history=rows,products=public),order,versions


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()[0]))
