"""Isolated material measurement. Reuse the installed AST and syscall boundary."""
import ast
import json
import math
import os
from pathlib import Path
import sys
import warnings

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"generative"))
    from worker import BUILTINS, isolate, validate
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sql_worker


def python(data):
    trace = dict(engine="python-subset/1", executions=0)
    try:
        tree = ast.parse(data["query"])
        validate(tree, {"trial": dict(args=["data"], uses=[])})
        if any(isinstance(n, (ast.Set, ast.SetComp)) or isinstance(n, ast.Name) and n.id == "set"
               for n in ast.walk(tree)):
            raise ValueError("use ordered lists or dicts instead of sets")
        code = compile(tree, "<trial>", "exec")

        def measure(omit):
            env = {"__builtins__": BUILTINS.copy()}
            exec(code, env)
            notes = {name: [dict(zip(t["columns"], row, strict=True)) for row in t["rows"]]
                     if name != omit else [] for name, t in data["tables"].items()}
            snapshot = json.dumps(notes)
            trace["executions"] += 1
            grid = env["trial"](notes)
            if snapshot != json.dumps(notes):
                raise ValueError("input modified")
            if (type(grid) is not list or not 1 <= len(grid) <= 17 or type(grid[0]) is not list
                    or not 1 <= len(grid[0]) <= 10 or not all(type(c) is str for c in grid[0])):
                raise ValueError("return [header_list, row_list, ...] up to 16 records")
            for row in grid:
                if type(row) is not list or len(row) != len(grid[0]):
                    raise ValueError("rectangular lists required")
                for c in row:
                    if type(c) is int and abs(c) < 10**25 or type(c) is float and math.isfinite(c):
                        continue
                    if type(c) is not str or len(c) > 240 or not c.isprintable() or "<|" in c:
                        raise ValueError("invalid field")
            return grid[0], grid[1:]

        columns, rows = measure(None)
        changes = {}
        for name in data["tables"]:
            try:
                _, other = measure(name)
                changes[name] = sql_worker.bag(rows) != sql_worker.bag(other)
            except Exception:
                changes[name] = None
        ok = rows and any(changes.values()) and None not in changes.values()
        return dict(trace, status="sensitive" if ok else "inconclusive",
                    columns=columns, rows=rows, changed_on_removal=changes)
    except Exception as error:
        return dict(trace, status="invalid", reason=type(error).__name__+" "+str(error)[:140].replace("<|", ""))


if __name__ == "__main__":
    warnings.simplefilter("ignore")
    data = json.loads(sys.stdin.buffer.read(500000))
    isolate()
    result = python(data) if data["op"] == "python" else sql_worker.run(data)
    os.write(1, json.dumps(result, allow_nan=False).encode())
    os._exit(0)
