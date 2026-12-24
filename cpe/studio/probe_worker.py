"""Bounded JSON observations for maintenance. Execution exists only in an isolated child."""
import json

if __name__ == "__main__":
    import ast
    import keyword
    import os
    from pathlib import Path
    import sys
    import warnings

    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise SystemExit(1)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generative"))
    from worker import BUILTINS, exact, isolate, require, validate
else:
    from ..generative.worker import require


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


if __name__ == "__main__":
    warnings.simplefilter("ignore")
    data = sys.stdin.buffer.read(500_001)
    if len(data) > 500_000:
        raise SystemExit(1)
    isolate()

    def observe_probes(payload):
        """Single-function differential observation. No expectation or QA verdict."""
        try:
            require(type(payload) is dict and payload.keys() == {'source', 'spec'}, 'payload')
            source, spec = payload['source'], payload['spec']
            require(type(spec) is dict and spec.keys() == {'name', 'args', 'uses', 'probes'}, 'spec')
            name, args, probes = spec['name'], spec['args'], spec['probes']
            require(name.isidentifier() and not keyword.iskeyword(name) and not name.startswith('__')
                    and type(args) is list and len(args) == 1 and spec['uses'] == []
                    and type(source) is str and 0 < len(source) <= 8192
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

    answer = observe_probes(json.loads(data))
    os.write(1, json.dumps(answer, allow_nan=False).encode() + b"\n")
    os._exit(0)
