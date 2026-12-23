"""L3 expression checking and the installed, pure L0 lowering device.

Terms are data. Only validated identifiers, bounded integers and installed
templates can enter the generated source. Never execute a term here.
"""
import re

from ..plant import require, version
from ..resources import Device, Need

LOWER = Need("lower", "compiler", "typed-operation->statement/v1", "pure/v1", "production")
# v = sequence, s = integer. Repeated ports are significant.
SIGNATURES = {
    "v>v": "diff prefix unique reverse sort neg",
    "v>s": "sum count min max",
    "vs>v": "gt ge lt le eq ne add sub mul",
    "ss>s": "plus minus",
    "v>v s>s": "abs",
}
TYPES = {(op, sig[:-2]): sig[-1] for group, ops in SIGNATURES.items()
         for sig in group.split() for op in ops.split()}
RESERVED = {"sum", "len", "min", "max", "abs", "enumerate", "sorted", "range"}
OPS = dict(gt=">", ge=">=", lt="<", le="<=", eq="==", ne="!=",
           add="+", sub="-", mul="*", plus="+", minus="-")


def domain(api):
    # Called only after planning.intake (ASCII identifiers, arity and coverage).
    args = api["args"]
    require(1 <= len(args) <= 2 and not RESERVED.intersection([api["name"], *args]),
            "unsupported signature")

    def small(x):
        return type(x) is int and abs(x) <= 1000

    for case in api["tests"]:
        seq, *scalar = case["args"]
        require(type(seq) is list and len(seq) <= 32 and all(map(small, seq + scalar))
                and all(type(n) is int for n in case["expected"].values()), "series contract")


def _build(api, terms):
    """Intern common subexpressions. Postorder gives an acyclic schedule by construction."""
    domain(api)
    ports = dict(zip(api["args"], "vs"))
    nodes, schedule, carries = {}, [], {api["args"][0]}

    def parse(text):
        require(type(text) is str and 0 < len(text) <= 320, "expression length")
        tokens = re.findall(r"[a-z][a-z0-9_]*|-?[0-9]+|\S", text)
        require(len(tokens) <= 128, "expression budget")
        pos = 0

        def take():
            nonlocal pos
            require(pos < len(tokens), "incomplete expression")
            pos += 1
            return tokens[pos-1]

        def visit(depth):
            require(depth <= 10, "expression depth")
            name = take()
            if tokens[pos:pos+1] != ["("]:
                if name in ports:
                    return name, ports[name]
                require(re.fullmatch("-?[0-9]{1,4}", name) and abs(int(name)) <= 1000,
                        "unknown input or literal")
                return str(int(name)), "s"
            take()
            items = [visit(depth+1)]
            if tokens[pos:pos+1] == [","]:
                take()
                items.append(visit(depth+1))
            require(take() == ")", "expected closing parenthesis")
            inputs = "".join(t for _, t in items)
            output = TYPES.get((name, inputs))
            require(output, "unsupported operation or argument types: " + name + "/" + inputs)
            parents = [key for key, _ in items]
            node = dict(op=name, args=parents, types=inputs, result=output,
                        deps=list(dict.fromkeys(k for k in parents if k in nodes)))
            key = "_n" + version(node)[:16]
            if key not in nodes:
                require(len(nodes) < 40, "node budget")
                nodes[key] = node
                schedule.append(key)
                if carries.intersection(parents):
                    carries.add(key)
            require(nodes[key] == node, "node collision")
            return key, output

        ref, kind = visit(0)
        require(pos == len(tokens) and kind == "s" and ref in carries, "need a complete scalar expression")
        return ref

    roots = {field: parse(terms[field]) for field in sorted(terms)}
    return dict(nodes=nodes, schedule=schedule, outputs=roots)


def projection(api, term):
    """Non-dispatchable hypothesis. A field may use a subset of inputs."""
    return _build(api, {"projection": term})


def compile_terms(api, terms):
    require(type(terms) is dict and terms.keys() == api["fields"].keys(), "output coverage")
    plan = _build(api, terms)
    used = {k for node in plan["nodes"].values() for k in node["args"]}
    require(set(api["args"]) <= used, "unused parameter")
    return plan


def lower(node):
    x, *rest = node["args"]
    op = node["op"]
    if op in OPS:
        sign, y = OPS[op], rest[0]
        if op in ("plus", "minus"):
            return f"{x} {sign} {y}"
        if op in ("add", "sub", "mul"):
            return f"[_v {sign} {y} for _v in {x}]"
        return f"[_v for _v in {x} if _v {sign} {y}]"
    if node["types"] == "s":
        require(op == "abs", "scalar template")
        return f"abs({x})"
    templates = {
        "diff": "[{0}[_i] - {0}[_i-1] for _i in range(1, len({0}))]",
        "prefix": "[sum({0}[:_i+1]) for _i in range(len({0}))]",
        "unique": "[_v for _i, _v in enumerate({0}) if _v not in {0}[:_i]]",
        "reverse": "{0}[::-1]", "sort": "sorted({0})", "neg": "[-_v for _v in {0}]",
        "abs": "[abs(_v) for _v in {0}]", "sum": "sum({0})", "count": "len({0})",
        "min": "min({0}) if {0} else 0", "max": "max({0}) if {0} else 0",
    }
    return templates[op].format(x)


DEVICE = Device("series-python-v1", LOWER, frozenset({"L1"}), lower)


def assemble(api, outputs, lines):
    result = ", ".join(f"{k!r}: {v}" for k, v in outputs.items())
    return (f"def {api['name']}({', '.join(api['args'])}):\n"
            + "".join(f"    {k} = {v}\n" for k, v in lines.items())
            + "    return {" + result + "}\n")
