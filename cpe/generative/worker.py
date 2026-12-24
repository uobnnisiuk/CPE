"""Standalone judge for a restricted subset of Python, on Linux x86-64."""
import ast
import builtins
import ctypes as ct
import json
import keyword
import os
import resource
import subprocess
import sys
import warnings
import unicodedata  # load before denying filesystem access

BUILTINS = {n: getattr(builtins, n) for n in (
    'abs all any bool dict divmod enumerate filter float int isinstance len list map '
    'max min pow range reversed round set sorted str sum tuple zip ord chr'
).split()}
METHODS = set((
    'append clear copy count extend index insert pop remove reverse sort add discard '
    'union intersection difference issubset issuperset get items keys values setdefault '
    'update lower upper casefold startswith endswith split splitlines rsplit strip lstrip '
    'rstrip join replace find rfind isalpha isalnum isdigit isdecimal isspace islower '
    'isupper partition rpartition removeprefix removesuffix capitalize title zfill'
).split())
NODES = tuple(getattr(ast, n) for n in (
    'arguments arg Return Assign AugAssign For While If Expr Pass Break Continue '
    'BoolOp BinOp UnaryOp Lambda IfExp Dict Set ListComp SetComp DictComp GeneratorExp '
    'JoinedStr FormattedValue Compare Call Constant Attribute Subscript Name List Tuple Slice Load Store And Or '
    'Add Sub Mult Div FloorDiv Mod Pow LShift RShift BitOr BitXor BitAnd Invert Not '
    'UAdd USub Eq NotEq Lt LtE Gt GtE Is IsNot In NotIn comprehension keyword'
).split())
HELPERS = {'part_1', 'part_2', 'part_3'}


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def isolate():
    if sys.platform != 'linux' or os.uname().machine != 'x86_64' or not sys.flags.isolated:
        raise OSError('unsupported worker')
    for what, cap in ((resource.RLIMIT_CPU, 1), (resource.RLIMIT_AS, 128 << 20),
                      (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(what, (cap, cap))
    lib = ct.CDLL('libseccomp.so.2')
    ptr, uint, integer = ct.c_void_p, ct.c_uint32, ct.c_int

    class Cmp(ct.Structure):
        _fields_ = [('arg', uint), ('op', integer), ('a', ct.c_uint64), ('b', ct.c_uint64)]

    lib.seccomp_init.argtypes = [uint]
    lib.seccomp_init.restype = ptr
    lib.seccomp_rule_add_array.argtypes = [ptr, uint, integer, uint, ct.POINTER(Cmp)]
    lib.seccomp_syscall_resolve_name.argtypes = [ct.c_char_p]
    lib.seccomp_load.argtypes = [ptr]
    ctx = lib.seccomp_init(0x00050001)  # SCMP_ACT_ERRNO(EPERM), including implicit file reads
    if not ctx:
        raise OSError('seccomp_init')
    rules = {name: None for name in ('exit', 'exit_group', 'brk', 'munmap', 'mremap', 'madvise')}
    rules['write'] = Cmp(0, 4, 1, 0)       # EQ stdout
    rules['mmap'] = Cmp(3, 7, 0x20, 0x20)  # MASKED_EQ MAP_ANONYMOUS
    for name, cond in rules.items():
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        if nr < 0 or lib.seccomp_rule_add_array(ctx, 0x7fff0000, nr, int(cond is not None), cond):
            raise OSError('seccomp rule')
    if lib.seccomp_load(ctx):
        raise OSError('seccomp_load')


def validate(tree, contracts):
    names = set(contracts)
    require(all(type(n) is ast.FunctionDef for n in tree.body), 'only top-level functions')
    require(sorted(n.name for n in tree.body) == sorted(names), 'function set mismatch')
    for fn in tree.body:
        spec = contracts[fn.name]
        require(not (fn.decorator_list or fn.type_params or fn.returns), 'plain definitions only')
        require([a.arg for a in fn.args.args] == spec['args'], 'signature ' + fn.name)
        calls = set()
        for node in ast.walk(fn):
            if node is fn:
                continue
            require(isinstance(node, NODES), 'forbidden ' + type(node).__name__)
            if isinstance(node, ast.arguments):
                require(not (node.posonlyargs or node.defaults or node.kwonlyargs or
                             node.vararg or node.kwarg), 'positional arguments only')
            if isinstance(node, ast.arg):
                require(not node.annotation and node.arg not in names, 'invalid parameter')
            if isinstance(node, ast.Name):
                require(not node.id.startswith('__'), 'reserved name')
                require(node.id not in names or isinstance(node.ctx, ast.Load), 'shadowed function')
            if isinstance(node, ast.Attribute):
                require(isinstance(node.ctx, ast.Load) and node.attr in METHODS, 'forbidden attribute')
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    name = node.func.id
                    if name in names:
                        calls.add(name)
                    else:
                        require(name in BUILTINS, 'forbidden call ' + name)
                else:
                    require(isinstance(node.func, ast.Attribute), 'indirect call')
        require(calls == set(spec['uses']), 'direct dependencies ' + fn.name)
        for node in ast.walk(fn):
            if isinstance(node, ast.Name) and node.id in names:
                require(node.id in calls, 'undeclared dependency')


def external_contract(funcs):
    """The caller supplies only the public API, never a candidate's decomposition."""
    require(type(funcs) is list and len(funcs) == 1, 'single public function')
    spec = funcs[0]
    name, args = spec['name'], spec['args']
    require(spec['uses'] == [] and name not in HELPERS, 'external interface')
    require(type(args) is list and len(args) == len(set(args)) and
            all(arg.isidentifier() and not keyword.iskeyword(arg) and not arg.startswith('__')
                and arg != name and arg not in HELPERS for arg in args), 'external arguments')
    require(all(type(test['args']) is list for test in spec['tests']), 'external cases')


def validate_external(tree, spec):
    """Infer direct calls under isolation. Only the public contract has test cases."""
    public = spec['name']
    names = HELPERS | {public}
    inferred = {public: spec}
    for fn in tree.body:
        require(type(fn) is ast.FunctionDef and fn.name in names, 'function set mismatch')
        uses = {node.func.id for node in ast.walk(fn) if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name) and node.func.id in names}
        inferred[fn.name] = dict(args=spec['args'], uses=uses)
    validate(tree, inferred)

    reached = set()

    def visit(name, path):
        require(name not in path, 'cyclic dependency')
        if name not in reached:
            reached.add(name)
            for dep in inferred[name]['uses']:
                visit(dep, path | {name})

    visit(public, set())
    require(reached == inferred.keys(), 'unused helper')


def exact(x, y):
    if type(x) is not type(y):
        return False
    if isinstance(y, list):
        return len(x) == len(y) and all(exact(a, b) for a, b in zip(x, y))
    if isinstance(y, dict):
        return x.keys() == y.keys() and all(exact(x[k], value) for k, value in y.items())
    return x == y


def short(x):
    return repr(x)[:140] if type(x) in (list, dict, str, int, float, bool, type(None)) else type(x).__name__


def result(verdict, n=0, *errors):
    return dict(verdict=verdict, checked=n, errors=list(errors))


def observed_value(value):
    """Keep only complete, bounded JSON values. Never coerce tuples or keys."""
    remaining = 256

    def check(x, depth):
        nonlocal remaining
        remaining -= 1
        require(remaining >= 0 and depth <= 8, 'output limit')
        if type(x) is list:
            for item in x:
                check(item, depth + 1)
        elif type(x) is dict:
            for key, item in x.items():
                require(type(key) is str, 'key')
                check(key, depth + 1)
                check(item, depth + 1)
        elif type(x) is str:
            require(len(x) <= 4096 and '<|' not in x, 'string')
        else:
            require(type(x) in (int, float, bool, type(None)), 'type')

    try:
        check(value, 0)
        require(len(json.dumps(value, allow_nan=False, ensure_ascii=False).encode()) <= 4096,
                'output limit')
    except (ValueError, OverflowError):
        return dict(error='unsupported or oversized return')
    return dict(value=value)


def observe_probes(source, spec):
    """Single-function differential observation. No expectation or QA verdict."""
    try:
        name, args, probes = spec['name'], spec['args'], spec['probes']
        require(name.isidentifier() and not keyword.iskeyword(name) and not name.startswith('__')
                and type(args) is list and len(args) == 1 and spec['uses'] == []
                and type(source) is str and len(source) <= 8192
                and type(probes) is list and 1 <= len(probes) <= 16, 'probe contract')
        for seq in probes:
            require(type(seq) is list and len(seq) <= 30 and all(
                (type(x) is int and abs(x) <= 1000000) or
                (type(x) is str and len(x) <= 80 and '<|' not in x) for x in seq), 'probe input')
        tree = ast.parse(source)
        validate(tree, {name: spec})
        env = {'__builtins__': BUILTINS.copy()}
        exec(compile(tree, '<candidate>', 'exec'), env)
    except Exception:
        return dict(error='invalid candidate or probe contract')
    rows = []
    for seq in probes:
        sample = seq.copy()
        try:
            actual = env[name](sample)
        except (MemoryError, RecursionError):
            return dict(error='candidate resource limit')
        except Exception as exc:
            row = dict(error='raised ' + type(exc).__name__)
        else:
            row = observed_value(actual)
        if not exact(sample, seq):
            row = dict(error='modified input arguments')
        rows.append(row)
    return dict(observations=rows)


def evaluate(payload):
    checked = 0
    try:
        funcs = payload['functions']
        if (payload.get('observe') is True and payload.get('external') is False
                and type(funcs) is list and len(funcs) == 1 and type(funcs[0]) is dict
                and funcs[0].keys() == {'name', 'args', 'uses', 'probes'}):
            return observe_probes(payload['source'], funcs[0])
        contracts = {f['name']: f for f in funcs}
        require(contracts and len(contracts) == len(funcs), 'contract')
        for name, spec in contracts.items():
            require(name.isidentifier() and not keyword.iskeyword(name) and not name.startswith('__'), 'name')
            require(set(spec['uses']) <= contracts.keys() - {name}, 'uses')
            require(isinstance(spec['tests'], list) and spec['tests'], 'tests')
            for test in spec['tests']:
                require(len(test['args']) == len(spec['args']) and 'expected' in test, 'test')
        external = payload.get('external') is True
        if external:
            external_contract(funcs)
        source = payload['source']
    except (ValueError, KeyError, TypeError, AttributeError):
        return result('Inconclusive', 0, 'invalid test contract')
    try:
        tree = ast.parse(source)
        if external:
            validate_external(tree, funcs[0])
        else:
            validate(tree, contracts)
        env = {'__builtins__': BUILTINS.copy()}
        collect = payload.get("observe") is True
        failures, cells = [], []
        exec(compile(tree, '<candidate>', 'exec'), env)
        for name, spec in contracts.items():
            for test in spec['tests']:
                checked += 1
                args, expected = test['args'], test['expected']
                context = f'{name} args={short(args)} expected={short(expected)}'
                try:
                    snapshot = json.dumps(args, sort_keys=True)
                    actual = env[name](*args)
                    if json.dumps(args, sort_keys=True) != snapshot:
                        failures.append([checked, name + ' modified input arguments'])
                        break
                    # Diagnostic only. Never substitute individual fields for whole-result QA.
                    if collect and len(contracts) == 1 and type(expected) is dict:
                        for key, value in expected.items():
                            present = type(actual) is dict and key in actual
                            cells.append({"case": checked, "key": key,
                                          "pass": present and exact(actual[key], value),
                                          "actual": short(actual[key]) if present else "(missing)"})
                    if exact(actual, expected):
                        continue
                    detail = context + ' actual=' + short(actual)
                except Exception as exc:
                    detail = context + ' raised=' + type(exc).__name__
                failures.append([checked, detail])
                if not collect:
                    break
            if failures and (not collect or failures[-1][1] == name + ' modified input arguments'):
                break
        if failures:
            answer = result('Fail', checked, failures[0][1])
            if collect:
                answer["failures"] = failures
                if cells:
                    answer["cells"] = cells
            return answer
    except Exception as exc:
        return result('Fail', checked, type(exc).__name__ + ' ' + str(exc)[:160])
    return result('Pass', checked)


def child(data):
    warnings.simplefilter('ignore')
    try:
        payload = json.loads(data)
        isolate()
    except Exception:
        return result('Inconclusive', 0, 'isolation or input unavailable')
    return evaluate(payload)


def supervise(data):
    try:
        run = subprocess.run([sys.executable, '-I', '-B', '-S', os.path.abspath(__file__), '--child'],
                             input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             timeout=3, env={}, cwd='/', close_fds=True)
        if not run.returncode:
            return json.loads(run.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return result('Inconclusive', 0, 'worker resource or isolation failure')


if __name__ == '__main__':
    data = sys.stdin.buffer.read(2_000_001)
    if len(data) > 2_000_000:
        answer = result('Inconclusive', 0, 'input too large')
    else:
        answer = child(data) if sys.argv[1:] == ['--child'] else supervise(data)
    os.write(1, json.dumps(answer, ensure_ascii=True).encode() + b'\n')
    os._exit(0)
