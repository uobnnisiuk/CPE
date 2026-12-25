"""Capture an intermediate table without guessing the missing end of a calculation."""
import ast

from ..plant import version, require
from . import compose, instruments as io


def instrument(program):
    if not compose.clean(program,3000):
        return None
    lines = program.splitlines()
    if not lines or lines[0]!="def trial(_adapter_input):":
        return None
    # No repairing expressions or entering an unfinished loop. Require a later
    # dedented statement to delimit the work we are going to observe.
    for stop in range(len(lines)-1,1,-1):
        tail = lines[stop]
        if not tail.strip() or tail.lstrip().startswith("#"):
            continue
        try:
            root = ast.parse("\n".join(lines[:stop]))
            if len(root.body)!=1 or not isinstance(root.body[0],ast.FunctionDef):
                continue
            fn = root.body[0]
            loop = fn.body[-1]
            if (not isinstance(loop,ast.For) or
                    len(tail)-len(tail.lstrip())!=loop.col_offset or
                    any(isinstance(n,(ast.Return,ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))
                        for stmt in fn.body for n in ast.walk(stmt))):
                continue
            tables = {s.targets[0].id for s in fn.body[:-1] if isinstance(s,ast.Assign)
                      and len(s.targets)==1 and isinstance(s.targets[0],ast.Name)
                      and isinstance(s.value,ast.Dict) and not s.value.keys}
            written = {n.value.id for n in ast.walk(loop) if isinstance(n,ast.Subscript)
                       and isinstance(n.ctx,ast.Store) and isinstance(n.value,ast.Name)}
            if len(tables & written)!=1:
                continue
            name, = tables & written
            if any(isinstance(n,ast.Name) and n.id in ("str","row_key") for n in ast.walk(fn)):
                continue
            # Same code up to the cut. The new return projects existing pairs only.
            source = ast.unparse(fn)+f"\n    return [[str(row_key), {name}[row_key]] for row_key in {name}]\n"
            return dict(table=name,through=loop.end_lineno,source=source)
        except (SyntaxError,ValueError,OverflowError,RecursionError):
            continue
    return None


def report(order, program, observation):
    require(order["kind"]=="argument" and observation["source"]==version(program), "wrong projection")
    base = dict(artifact=version(program),contract=version(order),status="unavailable",
                runs=observation["runs"],calculation=observation,
                scope="instrumented prefix only; table entries may be inapplicable")
    rows = observation.get("result")
    if observation["status"]!="observed" or type(rows) is not list or not 1<=len(rows)<=16:
        return base
    values, labels = {}, {}
    for i,row in enumerate(rows,1):
        if (type(row) is not list or len(row)!=2 or not compose.clean(row[0],80)
                or row[0] in labels.values() or type(row[1]) not in (int,float)):
            return base
        labels[f"r{i}"], values[f"r{i}"] = row
    return dict(base,status="recorded",labels=labels,payload=values)


def expose(data):
    return io.compact({"@"+k:dict(index=data["labels"][k],value=v) for k,v in data["payload"].items()})
