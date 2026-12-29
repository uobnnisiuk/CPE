"""Post-seal experiment only. Reuse scalar arithmetic and infer a fixed partition from counts."""
import ast
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import bridge, branching, instruments, workshop
from cpe.studio.work import content
from study_relations205 import material, selected

REDUCERS = ("part[0]","part[-1]","min(part)","max(part)","sum(part)")


def transforms(source):
    # Installed function already passed the original isolated module parser.
    yield dict(expr="value",line=None,variable=None)
    allowed = (ast.BinOp,ast.Name,ast.Load,ast.Constant,ast.Add,ast.Sub,ast.Mult,ast.FloorDiv,ast.Mod)
    seen = {"value"}
    for stmt in ast.walk(ast.parse(source)):
        if not isinstance(stmt,ast.Assign) or not isinstance(stmt.value,ast.BinOp):
            continue
        nodes = list(ast.walk(stmt.value))
        if len(nodes)>24 or any(not isinstance(n,allowed) or
                isinstance(n,ast.Constant) and type(n.value) is not int for n in nodes):
            continue
        names = {n.id for n in nodes if isinstance(n,ast.Name)}
        if len(names)!=1:
            continue
        for n in nodes:
            if isinstance(n,ast.Name):
                n.id = "value"
        expr = ast.unparse(stmt.value)
        if expr not in seen:
            seen.add(expr)
            yield dict(expr=expr,line=stmt.lineno,variable=next(iter(names)))


def plans():
    rows = {}
    for s in ("a","b"):
        order,book = material(209,"q1",s,None)
        d = selected(book[:2])
        job = bridge.opportunity(order,d)
        target,provider = job["target"],job["provider"]
        original = d["units"][target]
        counts = [(len(e["xs"]),len(e["needed"])) for e in job["examples"]]
        widths = [w for w in range(1,max(n for n,m in counts)+2)
                  if all((n+w-1)//w==m for n,m in counts)]
        require(len(widths)==1 and max(m for n,m in counts)>1,"not identified")
        w, = widths
        choice = rows[s] = dict(held=version(d["text"]),provider=provider,target=target,counts=counts,
            width=w,options=[],controls=[])
        def build(code,method,transform):
            code += (f"    out = []\n    for i in range(0,len(feed),{w}):\n"
                     f"        part = feed[i:i+{w}]\n        value = {method}\n"
                     "        out.append("+transform["expr"]+")\n    return out\n")
            product = content(workshop.combine(d,target,code),order)
            sample = instruments.incident(order,product)
            return dict(method=method,transform=transform,code=product,
                        passed=branching.trace(order,sample)["passed"],public=sample["verdict"])
        start = f"def {target}(xs):\n    feed = "
        for transform in transforms(original):
            for method in REDUCERS:
                choice["options"].append(build(start+provider+"(xs)\n",method,transform))
        matches = [i for i,row in enumerate(choice["options"]) if row["public"]=="Pass"]
        if len(matches)==1:
            choice["selected"] = matches[0]
            match = choice["options"][matches[0]]
            method = match["method"]
            raw = build(start+"xs\n",method,match["transform"])
            last = ast.parse(original).body[0].body[-1]
            require(isinstance(last,ast.Return) and isinstance(last.value,ast.Name),"not a returned column")
            self = "".join(original.splitlines(keepends=True)[:last.lineno-1])
            retained = build(self+"    feed = "+last.value.id+"\n",method,next(transforms(original)))
            choice["controls"] = [dict(raw,feed="input"),dict(retained,feed="original consumer")]
    return rows


def assess(path,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = decode(read(path))
    require(encode(rows)==encode(plans()),"option drift")
    bank = snapshot(private/"e209/exam",decode(read(Path("records/e209/results.json")))["criteria"])
    tests = decode(bank["q1.exam.json"])
    result = {}
    for s,row in rows.items():
        order,_ = material(209,"q1",s,None)
        def hits(proposal):
            ids = outcomes(order,proposal["code"],tests)
            return len(ids) if ids is not None else None
        result[s] = {name:[hits(p) for p in row[name]] for name in ("options","controls")}
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(*map(Path,sys.argv[1:])) if sys.argv[1:] else plans()))
