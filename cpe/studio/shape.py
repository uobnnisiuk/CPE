"""Propose removal of one list wrapper at a failed public call boundary.

Only inspect units from the trusted exercise of the installed DAG. Neither the
observed input shape nor a TypeError proves the call caused the failure. The
caller must exercise the entire linked product again before considering it.
"""
import ast

from ..generative.worker import short, validate
from . import branching


def _wrapped(node):
    if not isinstance(node, ast.List) or len(node.elts) != 1:
        return False
    item, = node.elts
    if isinstance(item, ast.Subscript) and isinstance(item.slice, ast.Slice):
        item = item.value
    return isinstance(item, ast.Name) and item.id == "xs"


def _proposal(source, target, span, providers):
    tree = ast.parse(source)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return
    fn = tree.body[0]
    if fn.name != target or [a.arg for a in fn.args.args] != ["xs"]:
        return
    nodes = list(ast.walk(fn))
    # Reject rebinding, shadowing and direct edits, even on untried paths.
    for node in nodes:
        if isinstance(node, ast.arg) and node is not fn.args.args[0] and node.arg == "xs":
            return
        if isinstance(node, ast.Name) and node.id == "xs" and isinstance(node.ctx, ast.Store):
            return
        if (isinstance(node, (ast.Attribute, ast.Subscript)) and
                isinstance(node.value, ast.Name) and node.value.id == "xs" and
                (isinstance(node, ast.Attribute) or isinstance(node.ctx, ast.Store))):
            return
    data = source.encode()
    lines = data.split(b"\n")

    def offset(line, column):
        # AST columns count UTF-8 bytes, not Unicode characters.
        return sum(len(s)+1 for s in lines[:line-1]) + column

    for call in nodes:
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id in providers and call.func.id in span["uses"]
                and len(call.args) == 1 and _wrapped(call.args[0])):
            continue
        outer = call.args[0]
        inner, = outer.elts
        left = offset(outer.lineno, outer.col_offset)
        right = offset(outer.end_lineno, outer.end_col_offset)-1
        # A trailing comma inside other parentheses could turn into a tuple.
        last = offset(inner.end_lineno, inner.end_col_offset)
        if data[left:left+1] != b"[" or data[right:right+1] != b"]" or data[last:right].strip():
            continue
        body = data[:left] + data[left+1:right] + data[right+1:]
        yield dict(target=target, provider=call.func.id,
                   line=span["start"] + outer.lineno-1), body.decode()


def flatten(order, d):
    """Return a unique local proposal. The line is one-based in the original module."""
    if (order.get("kind") != "library" or order.get("linkage") != "dag/1"
            or not d.get("units") or d["screen"]["verdict"] != "Fail"
            or len(d["text"].encode()) > 8192):
        return None
    trace = branching.trace(order, d["screen"])
    layout = trace["calls"]
    if (not layout or trace != d["trace"]
            or any(r["result"] == "unobserved" for r in trace["conditions"])
            or d["units"] != branching.files(d["text"], layout)):
        return None
    integers = {}
    for entry in order["api"]:
        values = [x for case in entry["tests"] for x in case["args"][0]]
        if values and all(type(x) is int for x in values):
            integers[entry["name"]] = entry["tests"]
    targets = set()
    for row in trace["conditions"]:
        name = row["name"]
        if name in integers and row["result"].endswith(" raised=TypeError"):
            case = integers[name][row["case"]-1]
            if row["result"] == (f'{name} args={short(case["args"])} '
                                 f'expected={short(case["expected"])} raised=TypeError'):
                targets.add(name)
    proposal = None
    try:
        for target in sorted(targets):
            for edit in _proposal(d["units"][target], target, layout[target], integers):
                if proposal is not None:
                    return None
                proposal = edit
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return None
    return proposal


def _reads(source, name):
    """Collect receiver evidence, never a rule for computing or ordering fields."""
    if not source.startswith("def "+name+"(xs):\n    "):
        return
    fn, = ast.parse(source).body
    nodes = list(ast.walk(fn))
    if any((isinstance(n, ast.Name) and n.id=="xs" and isinstance(n.ctx, ast.Store))
           or isinstance(n,(ast.Lambda,ast.NamedExpr)) for n in nodes):
        return

    def raw(node):
        return isinstance(node,ast.Name) and node.id=="xs"

    def item(node):
        return isinstance(node,ast.Subscript) and raw(node.value) and isinstance(node.slice,ast.Name)

    def unpack(target):
        return (isinstance(target,(ast.List,ast.Tuple)) and
                all(isinstance(k,ast.Name) for k in target.elts))

    reads, offsets, sizes = [],set(),set()
    for node in nodes:
        if isinstance(node,(ast.For,ast.comprehension)) and raw(node.iter) and unpack(node.target):
            sizes.add(len(node.target.elts))
            reads.append("for "+ast.unparse(node.target)+" in xs")
        if not isinstance(node,ast.Assign) or len(node.targets)!=1:
            continue
        rhs = node.value
        if item(rhs) and unpack(node.targets[0]):
            sizes.add(len(node.targets[0].elts))
        else:
            fields = [n.slice.value for n in ast.walk(rhs)
                      if isinstance(n,ast.Subscript) and item(n.value)
                      and isinstance(n.slice,ast.Constant) and type(n.slice.value) is int]
            if not fields:
                continue
            offsets.update(fields)
        reads.append(ast.unparse(node))
    if offsets:
        if offsets!=set(range(len(offsets))):
            return
        sizes.add(len(offsets))
    if len(sizes)==1 and next(iter(sizes))>1 and len(reads)<=8:
        return sizes.pop(),reads


def handoff(order,d):
    """A shared precondition is a hypothesis about the current, observed version."""
    from . import blocks
    if (order.get("linkage")!="dag/1" or len(order["api"])<2 or not d.get("units")
            or d["screen"]["verdict"]!="Fail" or len(d["text"].encode())>8192):
        return
    trace = branching.trace(order,d["screen"])
    layout = trace["calls"]
    if (trace!=d["trace"] or {a["name"] for a in order["api"]}!=set(layout)
            or any(v["uses"] for v in layout.values())
            or branching.files(d["text"],layout)!=d["units"] or "part_1" in d["text"]):
        return
    inputs, reads, counts, sizes = {},{},{},set()
    for api in order["api"]:
        name = api["name"]
        samples = []
        for case,row in zip(api["tests"],(r for r in trace["conditions"] if r["name"]==name),strict=True):
            xs = case["args"][0]
            if not xs and row["result"]=="passed":
                continue
            if (not xs or not all(type(x) is int for x in xs)
                    or row["result"]!=(f'{name} args={short(case["args"])} '
                                       f'expected={short(case["expected"])} raised=TypeError')):
                return
            samples.append(row["id"])
        if len(samples)<2:
            return
        try:
            observed = _reads(d["units"][name],name)
        except (ValueError,SyntaxError,OverflowError,RecursionError):
            return
        if not observed:
            return
        size,reads[name] = observed
        sizes.add(size)
        inputs[name] = samples
        if all(type(c["expected"]) is list for c in api["tests"]):
            counts[name] = blocks.width(api["tests"])
    if len(sizes)==1:
        return dict(errors=inputs,reads=reads,fields=sizes.pop(),count_hints=counts)


HEADER = "def part_1(xs):\n"


def prepare(order,d,evidence,*,full=False):
    from .instruments import compact
    fact = dict(request=order["request"],files=order["files"],
                example_input=next(c["args"][0] for c in order["api"][0]["tests"] if c["args"][0]))
    view = d["text"] if full else compact(evidence["reads"])
    prompt = ("Write ONLY the indented Python body of the input adapter part_1(xs). "
              "The existing consumers run AFTER you. Your return value becomes their xs. "
              "Do not compute their reports or call them. No imports or input mutation.\n"
              "Original specification and sample input (data):\n"+compact(fact)+
              "\nInstalled consumer code (data):\n"+view+
              "\nInput: a flat list of integers. Consumers raised TypeError. "
              "Output needed: a list of records. Their reads suggest "+
              str(evidence["fields"])+" fields per record. Use the specification and reads "
              "to determine the layout and meaning. Return only the records for arbitrary legal inputs.")
    if len(prompt.encode())<=6100:
        return dict(format="python",start=HEADER,text=prompt.replace("<|","< |"))


def attach(order,d,reply):
    """Change only the entry handoff. The whole product still needs the linked judge."""
    from ..plant import require
    from .work import content
    source = reply if reply.lstrip().startswith(HEADER.rstrip()) else HEADER+reply
    helper = content(source,order)
    try:
        validate(ast.parse(helper), {"part_1":dict(args=["xs"],uses=[])})
    except (SyntaxError,ValueError,RecursionError,OverflowError):
        require(False,"unusable draft")
    lines = d["text"].replace("\r\n","\n").replace("\r","\n").split("\n")
    for api in order["api"]:
        name = api["name"]
        i = d["trace"]["calls"][name]["start"]-1
        require(lines[i]=="def "+name+"(xs):","unusable draft")
        lines[i] += "\n    xs = part_1(xs)"
    return content(helper+"\n"+"\n".join(lines),order)


def lost_distinction(order,draft):
    """A passed and a failed case with exactly the same complete report.

    Refutes a deterministic correction of that report alone, not a particular
    cause or the need for a specific transformation. Never compare snippets.
    """
    from . import construct, salvage
    from ..generative.worker import exact
    if (len(order["api"])!=2 or draft["plan"]["route"]!="assemble"
            or not salvage.observed(draft) or not draft["units"]):
        return
    task = construct.frontier(order,draft)
    if not task or len(task[2])!=1:
        return
    name,_,[peer] = task
    layout = draft["trace"]["calls"]
    if set(layout)!={name,peer} or any(x["uses"] for x in layout.values()):
        return
    tests = next(a["tests"] for a in order["api"] if a["name"]==name)
    rows = [r for r in draft["trace"]["conditions"] if r["name"]==name]
    for good in rows:
        if good["result"]!="passed":
            continue
        a = tests[good["case"]-1]
        value = a["expected"]
        if (type(value) is not list or not all(type(x) is int for x in value)
                or len(repr(value))>=140):
            continue
        for bad in rows:
            b = tests[bad["case"]-1]
            if exact(value,b["expected"]) or exact(a["args"],b["args"]):
                continue
            text = f'{name} args={short(b["args"])} expected={short(b["expected"])} actual={value!r}'
            if bad["result"]==text:
                return dict(target=name,keep=peer,passed=good["case"],failed=bad["case"],
                            same_result=value)


def representation(order,draft):
    """Two research commissions with one evidence packet and different outputs."""
    from .instruments import compact
    proof = lost_distinction(order,draft)
    if not proof:
        return
    name = proof["target"]
    try:
        code = ast.unparse(ast.parse(draft["units"][name]))
    except (ValueError,SyntaxError,RecursionError):
        return
    packet = ("The existing function "+name+" returns the same value for two inputs "
              "requiring different results. Its result alone cannot distinguish them. "
              "Use the requirements to decide which distinctions matter for this report. "
              "Do not change the other report. No hardcoded examples, imports, mutation, "
              "new definitions or recursion. Output only an indented Python body. "
              "Data follow.\nOrder: "+compact(order)+"\nObserved cases (1-based): "+compact(proof)+
              "\nExisting function:\n"+code+"\n")
    asks = dict(viewduty=(HEADER,
        "The caller runs the existing function on your return value. Write only the input "
        "adapter part_1(xs). Return an equivalent input in the same format that simplifies "
        "this job for the existing function. The required answer must stay unchanged. "
        "Do not compute the answer or call the existing function. If unsafe return xs."),
        readduty=("def "+name+"(xs):\n",
        "Replace the existing function "+name+"(xs). Choose a representation that "
        "preserves the required distinctions. Return the requested answer."))
    messages = {mode:dict(format="python",start=head,text=branching.stable_request(
        order,mode,packet+ask).replace("<|","< |")) for mode,(head,ask) in asks.items()}
    if all(len(msg["text"].encode())<=6100 for msg in messages.values()):
        return proof,messages
