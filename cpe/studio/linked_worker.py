"""Opt-in linked workspace. Load the original strict judge in a one-shot child."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import warnings


def inspect(source, functions, *, observe=False):
    from ..plant import decode, encode
    try:
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", Path(__file__).resolve()],
                              cwd="/", env={}, close_fds=True, timeout=3, check=True,
                              input=encode(dict(source=source,functions=functions,observe=observe)),
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return decode(proc.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return dict(verdict="Inconclusive",checked=0,errors=["worker unavailable"])


def linked_contract(tree, contracts):
    """Only a bounded direct DAG can be called. No aliases or unused helpers."""
    require(1 <= len(contracts) <= 6 and not set(contracts) & (HELPERS | set(BUILTINS)), 'interface')
    require(all(s['args'] == ['xs'] and not s['uses'] for s in contracts.values()), 'interface')
    names = HELPERS | set(contracts)
    inferred, layout = {}, {}
    for fn in tree.body:
        require(type(fn) is ast.FunctionDef and fn.name in names, 'function set mismatch')
        calls = {n.func for n in ast.walk(fn) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id in names}
        require(all(len(n.args)==1 and not n.keywords for n in ast.walk(fn)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    and n.func.id in names), 'dependency arity')
        require(all(n in calls for n in ast.walk(fn) if isinstance(n, ast.Name)
                    and n.id in names), 'function reference')
        deps = sorted({n.id for n in calls})
        inferred[fn.name] = dict(args=['xs'], uses=deps)
        layout[fn.name] = dict(start=fn.lineno, end=fn.end_lineno, uses=deps)
    require(contracts.keys() <= inferred.keys(), 'missing public function')
    validate(tree, inferred)
    reached = set()

    def visit(name, path):
        require(name in inferred and name not in path, 'undefined or cyclic call')
        if name not in reached:
            for dep in inferred[name]['uses']:
                visit(dep, path | {name})
            reached.add(name)

    for name in contracts:
        visit(name, set())
    require(reached == inferred.keys(), 'unused helper')
    return layout



def sample(source, spec):
    """This operation returns observations only. No inspection verdict."""
    from ..plant import decode, encode, Halt
    try:
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", Path(__file__).resolve(), "--sample"],
                              cwd="/", env={}, close_fds=True, timeout=3, check=True,
                              input=encode(dict(source=source, spec=spec)),
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return decode(proc.stdout)
    except (Halt, OSError, ValueError, subprocess.SubprocessError, RecursionError):
        return None


def matrix(source, names, probes):
    require(1 <= len(probes) <= 8 and all(type(x) is list for x in probes), "probes")
    tree = ast.parse(source)
    linked_contract(tree,{n:dict(args=["xs"],uses=[]) for n in names})
    env = {"__builtins__":BUILTINS.copy()}
    exec(compile(tree,"<candidate>","exec"),env)
    rows = []
    for xs in probes:
        row = {}
        for name in names:
            args = xs.copy()
            value = env[name](args)
            require(worker.exact(args,xs), "mutation")
            values = value if type(value) is list else [value]
            require(len(values)<=40 and all(type(v) in (int,bool,str) for v in values),
                    "unsupported return")
            require(len(json.dumps(value))<=1024 and "<|" not in str(value),"oversize")
            row[name] = value
        rows.append(row)
    return rows


if __name__ == "__main__":
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise SystemExit(1)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"generative"))
    import worker
    from worker import BUILTINS, HELPERS, validate, require

    warnings.simplefilter("ignore")
    raw = sys.stdin.buffer.read(2_000_001)
    if len(raw)>2_000_000:
        raise SystemExit(1)
    worker.isolate()
    job = json.loads(raw)
    if sys.argv[1:]==["--sample"]:
        answer = matrix(job["source"], **job["spec"])
        os.write(1,json.dumps(answer,allow_nan=False).encode()+b"\n")
        os._exit(0)
    require(job.keys()=={"source","functions","observe"}, "unexpected payload")
    layout = {}

    # Bind dependencies before the original judge executes the code. The
    # imported validate above is still the original full AST allowlist.
    def verify_links(tree, contracts):
        layout.update(linked_contract(tree, contracts))

    worker.validate = verify_links
    answer = worker.evaluate(job)
    if job["observe"] and layout:
        answer["layout"] = layout
    os.write(1,json.dumps(answer,allow_nan=False,ensure_ascii=True).encode()+b"\n")
    os._exit(0)
