"""Report method indicators and observed results separately, after every trial sealed."""
import ast
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import branching
from cross_capacity176 import SEEDS, SOURCE, TARGET, baseline
from cross_instruction178 import checked, STYLES
from study_movement153 import outcomes
from study_rounding176 import scope
from studio_evidence import snapshot


def method(text):
    try:
        entries = [f for f in ast.parse(text).body if isinstance(f,ast.FunctionDef) and f.name==TARGET]
    except (ValueError,SyntaxError,RecursionError):
        return None
    if len(entries)!=1:
        return None
    nodes = list(ast.walk(entries[0]))
    return dict(operations=Counter(type(x.op).__name__ for x in nodes if isinstance(x,ast.BinOp)),
                floats=sum(isinstance(x,ast.Constant) and type(x.value) is float for x in nodes),
                calls=Counter(x.func.id for x in nodes if isinstance(x,ast.Call) and
                              isinstance(x.func,ast.Name)))


def study(path,exam=None):
    raw = checked(path)
    order, base = baseline()
    if exam:
        key = "t1.exam.json"
        pins = decode(read(SOURCE/"criteria.json"))
        cases = decode(snapshot(exam,{key:pins[key]})[key])
        result = dict(cases=sum(len(a) for a in cases.values()), independent={})
        for name,s in raw.items():
            ok = outcomes(order,s["product"],cases)
            result["independent"][name] = len(ok) if ok is not None else None
        return result
    rows = {a:{str(b):dict(session=raw[a+str(b)]) for b in SEEDS} for a in STYLES}
    result = scope(dict(stages=rows))
    for style in STYLES:
        for seed in SEEDS:
            session = raw[style+str(seed)]
            # The scope check caches by source. Different sessions may emit
            # byte-identical products but have distinct costs and prompts.
            group = result["stages"][style]
            item = group[str(seed)] = dict(group[str(seed)])
            call, = [e["details"] for e in session["events"] if e["event"]=="Inference"]
            require(call["seed"]==seed and call["maximum"]==1000, "limits")
            trace = branching.trace(order,session["public"])
            units = branching.files(session["product"],trace["calls"])
            preserved = (units.keys()==base["units"].keys() and all(units[k]==v
                         for k,v in base["units"].items() if k!=TARGET))
            item.update(public=trace["passed"], method=method(session["product"]),
                        preserved=preserved, limited=call["response"]["limit"],
                        **{k:session[k] for k in ("input","output","wall_ns")})
    for k,total in result["diagnostic_cost"].items():
        require(sum(t[k] for group in result["stages"].values() for t in group.values())==total,
                "diagnostic resource attribution")
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
