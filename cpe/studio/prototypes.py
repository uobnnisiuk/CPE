"""Order-local experiments. Only the existing isolated worker executes a prototype."""
import ast
import re

from ..generative.worker import exact
from ..plant import encode, require, version
from ..resources import Device, Need
from . import compose, differential, instruments as io, links


class BadLink(Exception):
    pass


def expect(condition, reason):
    if not condition:
        raise BadLink(reason)


def body(program, name, arg):
    try:
        tree = ast.parse(program)
    except (SyntaxError, OverflowError, RecursionError, ValueError) as exc:
        raise BadLink("parse") from exc
    expect(len(tree.body)==1, "one function")
    fn = tree.body[0]
    expect(isinstance(fn, ast.FunctionDef) and fn.name == name and
            ast.unparse(fn.args)==arg and not fn.decorator_list and not fn.returns and
            not fn.type_params, "prototype signature")
    return fn


def start(order, stage):
    if order["kind"]=="argument":
        return "def trial():\n"
    return f'def {stage}({io.signature(order)["args"][0]}):\n'


def join(order, first, second=None):
    """Keep the measured statements. Only a final return may become a binding."""
    return join_signature(io.signature(order),first,second)


def join_signature(signature,first,second):
    arg = signature["args"][0]
    fn = body(first, "stage", arg)
    fn.name = signature["name"]
    if second is not None:
        last = fn.body[-1]
        expect(isinstance(last,ast.Return) and last.value is not None
                and sum(isinstance(n,ast.Return) for n in ast.walk(fn))==1
                and arg!="partial", "stage lacks a single join point")
        continuation = body(second, "finish", "partial")
        expect(not any(isinstance(n,ast.Name) and
                       (n.id==arg or (n.id=="partial" and not isinstance(n.ctx,ast.Load)))
                       for n in ast.walk(continuation)), "rebound or bypassed intermediate")
        expect(any(isinstance(n,ast.Name) and n.id=="partial" and isinstance(n.ctx,ast.Load)
                    for n in ast.walk(continuation)), "unused intermediate")
        fn.body[-1] = ast.Assign(targets=[ast.Name("partial",ast.Store())],value=last.value)
        fn.body.extend(continuation.body)
    try:
        result = ast.unparse(ast.fix_missing_locations(fn))
    except (ValueError, RecursionError, OverflowError) as exc:
        raise BadLink("assembly too complex") from exc
    return result+"\n"


def collision(order, payload):
    """A deterministic finish(partial) cannot separate this pair of serialized inputs."""
    observed = payload["observed"]
    cases = order["examples"]
    require(len(observed)==len(cases),"unpaired observations")
    for j, later in enumerate(observed):
        for i, earlier in enumerate(observed[:j]):
            if (encode(earlier)==encode(later) and
                    not exact(cases[i]["expected"],cases[j]["expected"])):
                return [i+1,j+1]
    return None


def measure(order, program):
    """Two process observations demonstrate repeatability on these inputs only."""
    sig = io.signature(order)
    spec = dict(sig,name="stage",probes=[row["args"][0] for row in order["examples"]])
    a,b = [differential._observe(program,spec) for _ in range(2)]
    rows,error = a
    if error or encode(a)!=encode(b) or any("value" not in r for r in rows):
        return None
    observed = [r["value"] for r in rows]
    if len(io.compact(observed))>1100:
        return None
    matches = [exact(r,t["expected"]) for r,t in zip(observed,order["examples"],strict=True)]
    return dict(observed=observed, matches=matches)


def source_index(order, raw):
    data = links.read_reply(raw, ["passages"])
    if not data or type(data["passages"]) is not list:
        return {}
    index = {}
    for text in data["passages"][:9]:
        if not compose.clean(text,320) or len(text.strip())<6:
            continue
        text = text.strip()
        matches = [(k,v.index(text)) for k,v in sorted(order["files"].items()) if text in v]
        if len(matches)==1 and all(p["quote"]!=text for p in index.values()):
            filename,offset = matches[0]
            index["s"+str(len(index)+1)] = dict(file=filename,offset=offset,quote=text)
    return index


def experiment(order, program):
    kind = order["kind"]
    base = dict(artifact=version(program), contract=version(order), status="unavailable",
                runs=0, scope="only the recorded source or inputs, interpretation open")
    if not compose.clean(program,3000):
        return base
    if kind=="writing":
        entries = source_index(order,program)
        if len({p["file"] for p in entries.values()})>=2:
            return dict(base,status="recorded", payload=entries)
    elif kind==io.CODE:
        base["runs"] = 2
        payload = measure(order,program)
        if payload is not None:
            return dict(base,status="recorded",payload=payload)
    else:
        require(kind=="argument","unknown trial kind")
        calculation = compose.explore(program)
        base.update(runs=calculation["runs"], calculation=calculation)
        values = calculation.get("result")
        if (calculation["status"]=="observed" and type(values) is dict and 0<len(values)<=16
                and all(re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}",k)
                        and type(v) in (int,float) for k,v in values.items())):
            return dict(base,status="recorded", payload=values)
    return base


DEVICE = Device("prototype/1", Need("prototype","sandbox","order+experiment/1",
                "bounded-result/1","production"),frozenset({"L1"}),experiment)


def bind_values(text, values):
    used = []
    def render(m):
        key = m[1]
        expect(key in values, "missing measurement")
        used.append(key)
        return str(values[key])
    rendered = re.sub(r"@([a-zA-Z][a-zA-Z0-9_]*)", render, text)
    expect("@" not in rendered,"unresolved field")
    return rendered, used


def paragraphs(raw, index):
    data = links.read_reply(raw, ["lines"])
    expect(data and type(data["lines"]) is list and 1<=len(data["lines"])<=8,"lines")
    lines, used = [], []
    for row in data["lines"]:
        expect(type(row) is dict and compose.clean(row.get("sentence"),500)
                and type(row.get("source")) is str and row["source"] in index, "invalid address")
        line = row["sentence"].strip()
        expect(not any(c in line for c in "[]\r\n"),"unbound source")
        used.append(row["source"])
        lines.append(line+" ["+index[used[-1]]["file"]+"]")
    return "\n".join(lines), used
