"""Pre-order L3 analysis. Never obtain an answer from the solution or the grader."""
import argparse
from copy import deepcopy
from collections import Counter
from fractions import Fraction
from pathlib import Path

from ..plant import (Guard, Ledger, Plant, decode, digest, encode, read, require,
                     safe_id, save_new, version)
from ..resources import Device, Need, Bank
from . import dataflow, hypotheses as h, planning


def vector(term, api, args):
    """Predict with trusted search operators alone. No generated code is run."""
    plan = dataflow.projection(api, term)
    values = dict(zip(api["args"], args))
    values["0"] = 0
    for key in plan["schedule"]:
        node = plan["nodes"][key]
        op = node["op"]
        a, *other = [values[k] for k in node["args"]]
        if op in h.UNARY:
            v = h.UNARY[op](a)
        elif op in h.REDUCE:
            v = h.REDUCE[op](a)
        elif op in h.FILTER:
            v = tuple(x for x in a if h.FILTER[op](x, other[0]))
        elif op in h.MAP:
            v = tuple(h.MAP[op](x, other[0]) for x in a)
        else:
            require(op in ("plus", "minus"), "outside search")
            v = a + other[0] if op == "plus" else a - other[0]
        values[key] = v
    return values[plan["outputs"]["projection"]]


def separation(api, choices, args):
    result = Fraction(0)
    for terms in choices.values():
        n = len(terms)
        if n >= 2:
            counts = Counter(vector(t, api, args) for t in terms)
            result += Fraction(n*n - sum(v*v for v in counts.values()), n*(n-1))
    return result


def issue(order, pool, mode):
    planning.intake(order, order["request"])
    api = order["interface"]
    dataflow.domain(api)
    require(mode in ("passive", "active", "diverse") and type(pool) is list and 0 < len(pool) <= 32,
            "query policy")
    used = {version(t["args"]) for t in api["tests"]}
    for args in pool:
        require(type(args) is list and len(args) == len(api["args"]) and version(args) not in used,
                "duplicate or invalid query input")
        used.add(version(args))
        dataflow.domain(dict(api, tests=[dict(args=args, expected={})]))
    result = h.search(api, list(api["fields"]), {}, probes=pool if mode == "diverse" else ())
    candidates = result["options"]
    scores = [separation(api, candidates, args) for args in pool]
    index = max(range(len(pool)), key=scores.__getitem__) if mode != "passive" else 0
    return dict(contract="question/1", source=version(order), pool=version(pool), mode=mode,
                candidates=candidates, scores=list(map(float, scores)), index=index,
                args=pool[index], cost={k: result[k] for k in ("transitions", "reductions", "combinations")})


def finalize(order, pool, query, answer):
    """Close a request for clarification. Create a new input, never rewrite G1."""
    require(version(query) == version(issue(order, pool, query["mode"])), "proposal drift")
    require(type(answer) is dict and answer.keys() == {"args", "expected"}
            and version(answer["args"]) == version(query["args"]), "unrelated answer")
    final = deepcopy(order)
    api = final["interface"]
    api["tests"].append(deepcopy(answer))
    planning.intake(final, final["request"])
    dataflow.domain(api)
    dropped = sum(vector(t, api, answer["args"]) != answer["expected"][field]
                  for field, choices in query["candidates"].items() for t in choices)
    result = h.search(api, list(api["fields"]), {})
    route = "menu" if all(result["options"].values()) else "clean"
    return final, route, dropped


def prepare(plant, task, src, pool, mode, *, reply=None):
    """Installation API. Either send one input or bind its owner's response.

    The L4 owner authorizes the question policy and supplies the response file.
    No arbitrary oracle, path, algorithm or tool is obtained from the order.
    """
    from copy import copy
    from ..plant import folder
    from .runtime import Inputs

    name = safe_id(task)
    questions = folder(plant.root/"queries")
    qfile = questions/(name+".json")
    final_path = folder(plant.root/"orders")/(name+".json")
    with plant.lock("worker", False):
        pins = Inputs(src)
        extra = {"pool": pool}
        if reply is not None:
            extra.update(query=qfile, answer=reply)
        for kind, path in extra.items():
            raw = read(path)
            require(len(raw) <= 100000, "preparation input")
            pins.paths[kind], pins.raw[kind], pins.hashes[kind] = path, raw, digest(raw)
        stage = "ask" if reply is None else "bind"
        workspace = copy(plant)
        workspace.runs = folder(plant.root/(".intake-"+stage))
        db = Ledger(workspace, name)
        guard = Guard(db, pins)
        guard.check()
        need = Need(stage, "design", "clarification/1", "bounded", "planning")
        device = Device(stage+"-v1", need, frozenset({"L3"}),
                        issue if reply is None else finalize, capacity=1)
        selected = Bank([device]).allocate(guard, need, "L3")
        order = decode(pins.raw["order"])
        inputs = decode(pins.raw["pool"])
        route = None
        if reply is None:
            result = selected.run(order, inputs, mode)
            path = qfile
            summary = dict(status="NeedsConfirmation", index=result["index"])
        else:
            query, response = decode(pins.raw["query"]), decode(pins.raw["answer"])
            require(mode == query["mode"] and set(response) == {"question", "answer"}
                    and response["question"] == version(query), "unbound clarification")
            result, route, dropped = selected.run(order, inputs, query, response["answer"])
            path = final_path
            summary = dict(status="Ready", route=route, eliminated=dropped)
        data = encode(result)
        db.send("observation", "XRI", "L3", "Prepared", call=guard.calls, device=selected.identity,
                source=pins.hashes, target=digest(data))
        with guard.commit("L3", stage):
            ref = db.put("L3", "summary", dict(summary, result=digest(data)))
            db.put("L4", "decision", dict(summary=ref, next=summary["status"]))
            db.seal()
            save_new(path, data)
        return dict(summary, target=digest(data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task")
    p.add_argument("src", type=Path)
    p.add_argument("pool", type=Path)
    p.add_argument("--mode", choices=("passive", "active", "diverse"), default="active")
    p.add_argument("--reply", type=Path)
    print(prepare(Plant(), **vars(p.parse_args())))
