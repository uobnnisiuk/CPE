"""Repeated observation of a virtual Python workspace, never a QA decision."""
from pathlib import Path
import re
import subprocess
import sys

MAX_BYTES = 131072


def valid(sources, entry, xs):
    return (type(sources) is dict and 1 <= len(sources) <= 8 and
            all(type(k) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,48}\.py", k) and
                type(v) is str and 0 < len(v) <= 32768 and "<|" not in v
                for k, v in sources.items()) and
            sum(len(v.encode()) for v in sources.values()) <= 32768 and
            type(entry) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", entry) and
            type(xs) is list and len(xs) <= 30 and all(
                type(x) is bool or (type(x) is int and abs(x) <= 1000000) or
                (type(x) is str and len(x) <= 80 and "<|" not in x) for x in xs))


def bounded(domains):
    if type(domains) is not list or not 1<=len(domains)<=16:
        return False
    size = 1
    for axis in domains:
        if (type(axis) is not list or not 1<=len(axis)<=256 or
                not all(type(x) is int and abs(x)<=1000000 for x in axis)
                or len(set(axis))!=len(axis)):
            return False
        size *= len(axis)
    return size<=32768


def run(sources, entry, xs, *, trace=True, domains=None):
    """One tool operation, two fresh children. Inconsistent results are unusable."""
    from ..plant import Halt, decode, encode
    try:
        if type(trace) is not bool or not valid(sources, entry, xs):
            raise ValueError
        if domains is not None and not bounded(domains):
            raise ValueError
        raw = encode(dict(sources=sources, entry=entry, xs=xs, trace=trace, domains=domains))
        if len(raw) > MAX_BYTES:
            raise ValueError
    except ValueError:
        return dict(ok=False, error="invalid experiment request", executions=0)

    results = []
    for _ in range(2):
        try:
            proc = subprocess.run([sys.executable, "-I", "-S", "-B", Path(__file__).resolve()],
                                  cwd="/", env={}, close_fds=True, timeout=3, check=True,
                                  input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            results.append(decode(proc.stdout))
        except (Halt, OSError, ValueError, subprocess.SubprocessError, RecursionError):
            results.append(dict(ok=False, error="resource or isolation failure"))
    if encode(results[0]) != encode(results[1]):
        return dict(ok=False, error="inconsistent observations", executions=2)
    return dict(results[0], executions=2)


if __name__ == "__main__":
    import ast
    import graphlib
    from itertools import product
    import json
    import os
    import warnings

    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise SystemExit(1)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from cpe.generative import worker
    from cpe.generative.worker import require
    from cpe.studio.probe_worker import observed_value

    warnings.simplefilter("ignore")
    payload = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise SystemExit(1)
    worker.isolate()

    def build(sources, entry):
        # Parse each file separately. Validator sees all definitions and dependencies.
        trees = {name: ast.parse(text, filename=name) for name, text in sources.items()}
        body = [fn for tree in trees.values() for fn in tree.body]
        require(1 <= len(body) <= 16 and all(type(f) is ast.FunctionDef for f in body),
                "expected 1-16 top-level functions")
        names = {fn.name for fn in body}
        require(len(names) == len(body) and entry in names, "duplicate or missing function")
        require(not names.intersection(worker.BUILTINS) and all(
            re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", n) and not n.startswith("__")
            for n in names), "invalid function name")
        specs = {}
        for fn in body:
            require(len(fn.args.args) == 1, "one parameter required in " + fn.name)
            calls = [node for node in ast.walk(fn) if type(node) is ast.Call
                     and type(node.func) is ast.Name and node.func.id in names]
            require(all(len(c.args) == 1 and not c.keywords for c in calls), "call arity")
            direct = {c.func for c in calls}
            require(all(n in direct for n in ast.walk(fn) if type(n) is ast.Name
                        and n.id in names), "function reference in " + fn.name)
            specs[fn.name] = dict(args=[fn.args.args[0].arg], uses={c.id for c in direct})
        worker.validate(ast.Module(body=body, type_ignores=[]), specs)
        graphlib.TopologicalSorter({k: v["uses"] for k, v in specs.items()}).prepare()
        return [compile(tree, name, "exec") for name, tree in trees.items()]

    def recorder(target, rows):
        """Sample entry-local changes at the next line/return, never retain frame objects."""
        last = {}
        previous = None
        events = 0

        def collect(frame, event, arg):
            nonlocal previous, events
            if frame.f_code is not target or event not in ("call", "line", "return"):
                return None
            if events >= 64 or len(rows) >= 12:
                frame.f_trace = None
                return None
            events += 1
            try:
                changes = {}
                for i, (name, value) in enumerate(frame.f_locals.items()):
                    if i >= 16:
                        break
                    if name.startswith("__") or not name.isidentifier() or len(name) > 48:
                        continue
                    saved = observed_value(value)
                    if "value" not in saved:
                        last.pop(name, None)
                        continue
                    snapshot = json.dumps(value, allow_nan=False, separators=(",", ":"))
                    if len(snapshot) <= 180 and snapshot != last.get(name):
                        if previous is not None:
                            changes[name] = json.loads(snapshot)
                        last[name] = snapshot
                if changes:
                    item = dict(after=previous, locals=changes)
                    if len(json.dumps(rows + [item])) <= 1536:
                        rows.append(item)
                previous = frame.f_lineno
            except Exception:
                # Skip diagnostics rather than failing the operation.
                frame.f_trace = None
                return None
            return collect

        return collect

    def search(fn, domains, profile):
        # Trusted caller inside the same isolated child. No new builtins in generated code.
        require(bounded(domains), "domains")
        seen,matched,counts,selected = 0,0,{},None
        live = []
        sample = None
        rank = (-1,-1)
        for point in product(*domains):
            args = list(point)
            flags = fn(args)
            require(worker.exact(args,list(point)), "modified input")
            require(type(flags) is dict and 0<len(flags)<=32 and all(
                type(k) is str and k.strip() and len(k)<=100 and "<|" not in k
                and type(v) is bool for k,v in flags.items()),"boolean predicates")
            if not counts:
                counts = dict.fromkeys(flags,0)
                live = [0]*len(flags)
            require(flags.keys()==counts.keys(), "varying predicates")
            for key,flag in flags.items():
                counts[key] += int(flag)
            if profile:
                # Use the first row's key order even when later rows reorder the dict.
                depth = 0
                for key in counts:
                    if not flags[key]:
                        break
                    live[depth] += 1
                    depth += 1
                score = (depth,sum(flags.values()))
                if score > rank:
                    sample,rank = list(point),score
            matched += int(all(flags.values()))
            if matched and selected is None:
                selected = list(point)
            seen += 1
        if profile:
            return dict(visited=seen,names=list(counts),remaining=live,sample=sample)
        return dict(visited=seen, matched=matched, hits=counts, first=selected)


    def observe(sources, entry, xs, trace, domains=None):
        require(type(trace) is bool and valid(sources, entry, xs), "request")
        try:
            files = build(sources, entry)
        except SyntaxError as exc:
            return dict(ok=False, error=f"{exc.filename}:{exc.lineno} {type(exc).__name__}")
        except graphlib.CycleError:
            return dict(ok=False, error="cyclic dependency")
        except ValueError as exc:
            return dict(ok=False, error=str(exc)[:120])
        env = {"__builtins__": worker.BUILTINS.copy()}
        args = xs.copy()
        rows = []
        try:
            for code in files:
                exec(code, env)
            if trace and domains is None:
                sys.settrace(recorder(env[entry].__code__, rows))
            value = env[entry](args) if domains is None else search(env[entry],domains,trace)
        except Exception as exc:
            sys.settrace(None)
            # Limit diagnostics to the innermost virtual source location and exception class.
            where = ""
            tb = exc.__traceback__
            while tb:
                name = tb.tb_frame.f_code.co_filename
                if name in sources:
                    where = f"{name}:{tb.tb_lineno} "
                tb = tb.tb_next
            result = dict(ok=False, error=where + type(exc).__name__)
        else:
            sys.settrace(None)
            result = observed_value(value)
            result["ok"] = "value" in result
        if not worker.exact(args, xs):
            return dict(ok=False, error="modified input arguments")
        if rows:
            result["trace"] = rows
        return result

    answer = observe(**json.loads(payload))
    os.write(1, json.dumps(answer, allow_nan=False).encode() + b"\n")
    os._exit(0)
