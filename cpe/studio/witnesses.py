"""Project successful environments out of the model's own finite search.

This adapter only understands a simple negative filter over an integer range.
It modifies a *copy* of the experiment. Only the existing isolated worker ever
executes that copy. The measured point set and interpretation stay separate.
"""
import ast

from ..plant import version
from . import instruments as io


def flag(statement, value):
    if (isinstance(statement, ast.Assign) and len(statement.targets)==1
            and isinstance(statement.targets[0],ast.Name)
            and isinstance(statement.value,ast.Constant) and statement.value.value is value):
        return statement.targets[0].id


def instrument(program):
    """Match a single flag, a single negative append and an unambiguous loop key."""
    try:
        tree = ast.parse(program)
        if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef):
            return
        fn = tree.body[0]
        if (fn.name!="trial" or [a.arg for a in fn.args.args]!=["xs"]
                or any(isinstance(n,ast.Name) and n.id=="xs" for n in ast.walk(fn))):
            return
        returns = [s for s in ast.walk(fn) if isinstance(s,ast.Return)]
        if len(returns)!=1 or not isinstance(returns[0].value,ast.Name):
            return
        collection = returns[0].value.id
        outer, = [s for s in fn.body if isinstance(s,ast.For)]
        if (not isinstance(outer.target,ast.Name) or not isinstance(outer.iter,ast.Call)
                or ast.unparse(outer.iter.func)!="range"):
            return
        key = outer.target.id
        bounds = [ast.literal_eval(a) for a in outer.iter.args]
        if not 1 <= len(bounds) <= 3 or not all(type(a) is int and abs(a)<=10000 for a in bounds):
            return
        domain = range(*bounds)
        hit, = [s for s in ast.walk(outer) if flag(s, True)]
        name = flag(hit, True)
        reset, = [s for s in outer.body if flag(s,False)==name]
        if not (reset.lineno < hit.lineno and isinstance(outer.body[-1],ast.If)
                and ast.unparse(outer.body[-1])==f"if not {name}:\n    {collection}.append({key})"):
            return
        if sum(isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store) and n.id==name
               for n in ast.walk(fn)) != 2:
            return
        # Return at the exact assignment site, before a loop counter can advance.
        parents = {child:node for node in ast.walk(fn) for child in ast.iter_child_nodes(node)}
        fields = []
        child = hit
        while child is not outer:
            owner = parents[child]
            if child not in getattr(owner,"body",[]):
                return
            for stmt in reversed(owner.body[:owner.body.index(child)]):
                if (isinstance(stmt,ast.Assign) and len(stmt.targets)==1
                        and isinstance(stmt.targets[0],ast.Name)):
                    fields.append(stmt.targets[0].id)
            if isinstance(owner,ast.For) and owner is not outer and isinstance(owner.target,ast.Name):
                fields.append(owner.target.id)
            child = owner
        fields = list(dict.fromkeys(f for f in reversed(fields) if f not in {key,name,collection}))
        if not 1<=len(fields)<=6:
            return
        data = ast.List([ast.Name(f, ast.Load()) for f in fields],ast.Load())
        owner = parents[hit]
        owner.body.insert(owner.body.index(hit),ast.Return(data))
        outer.body.insert(0,ast.parse(f"if {key} != xs[0]:\n    continue").body[0])
        returns[0].value = ast.Constant(None)
        code = ast.unparse(ast.fix_missing_locations(tree))+"\n"
        if len(code)<=3200 and "<|" not in code:
            return code, fields, domain, key, name
    except (ValueError, TypeError, SyntaxError, RecursionError, OverflowError, KeyError):
        return


def recover(program, obs, points, run):
    if version(program)!=obs["source"]:
        return
    binding = instrument(program)
    if not binding:
        return
    source, fields, domain, key, flag_name = binding
    sample = [n for n in points if n in domain]
    if len(sample)<2:
        return
    measured = run(source,sample)
    data = dict(source=source, observation=measured, fields=fields, key=key,
                flag=flag_name, usable=False)
    if measured["status"]!="observed":
        return data
    pairs = measured["pairs"]
    if not all((x is None)==(n in obs["result"]) and
               (x is None or (type(x) is list and len(x)==len(fields)
                              and all(type(v) in (int,float) for v in x)))
               for n,x in pairs):
        return data
    data["usable"] = True
    return data


def display(data, obs):
    missing = obs["result"]
    points = data["observation"]["pairs"]
    return ("\nMeasurements for the finite search, subject to the ORIGINAL assumptions. "
            "Validate the mapping yourself. The complete list retained by the negative filter "
            "was "+io.compact(missing)+". Its LARGEST observed entry was "+str(missing[-1])+
            ". For each sampled input, a successful trace captured these local variables: "+
            io.compact(data["fields"])+". An empty witness (null) means no success was "
            "observed on that input.\n[input, witness] pairs: "+io.compact(points)+
            "\nUse valid witnesses for the specific case and to establish consecutive base cases. "
            "Justify the negative boundary explicitly and extend beyond the tested range by proof."+additive(points))


def additive(pairs):
    """Infer a candidate basis from actual unit vectors and test every available witness."""
    rows = [(n, xs) for n,xs in pairs if xs is not None]
    if not rows or not rows[0][1]:
        return ""
    width = len(rows[0][1])
    if any(len(xs)!=width or not all(type(x) in (int,float) and 0<=x<=10000 and int(x)==x
                                     for x in xs) for _,xs in rows):
        return ""
    weights = []
    for i in range(width):
        hits = [n for n,xs in rows if xs==[int(j==i) for j in range(width)]]
        if len(hits)!=1 or hits[0]<=0:
            return ""
        weights.append(hits[0])
    if len(rows)<=width or any(sum(x*w for x,w in zip(xs,weights))!=n for n,xs in rows):
        return ""
    formulas = []
    for n,xs in rows:
        terms = [str(w) if x==1 else f"{int(x)}*{w}" for w,x in zip(weights,xs) if x]
        if terms:
            formulas.append(str(n)+"="+"+".join(terms))
    return ("\nCandidate additive interpretation from unit examples. Use ONLY if the request "
            "supports these increments. Verified identities: "+", ".join(formulas)+
            ". If allowed, a run of "+str(min(weights))+" consecutive successes suffices to "
            "extend upward by adding "+str(min(weights))+" repeatedly. Show the base cases.")
