"""L3. Compile an interface attachment, solicit an execution plan and validate it."""
from graphlib import TopologicalSorter
import json
import keyword
import re

from ..plant import Halt, decode, require, version
from . import grouping, reports
from .equipment import INFER, TEST, QA, LIMITS


def identifier(x):
    return (type(x) is str and re.fullmatch("[a-z][a-z0-9_]{0,47}", x)
            and not keyword.iskeyword(x) and x not in {"qa", "module", "plan"})


def compile_order(order, request):
    require(type(order) is dict and set(order) == {"request", "functions"} and
            type(request) is str and request == order["request"] and 0 < len(request) <= 500,
            "unbound request")
    functions = order["functions"]
    require(type(functions) is list and 1 <= len(functions) <= 3 and
            "<|" not in json.dumps(order) and len(json.dumps(order)) < 6400, "order bounds")
    specs = {}
    for f in functions:
        require(type(f) is dict and set(f) == {"name", "args", "uses", "spec", "tests"}
                and identifier(f["name"]) and f["name"] not in specs
                and type(f["spec"]) is str and 0 < len(f["spec"]) <= 1200, "interface")
        for field in ("args", "uses"):
            values = f[field]
            require(type(values) is list and all(map(identifier, values)) and
                    len(set(values)) == len(values), "invalid names")
        require(type(f["tests"]) is list and 0 < len(f["tests"]) <= 20 and
                all(type(t) is dict and set(t) == {"args", "expected"} and type(t["args"]) is list
                    and len(t["args"]) == len(f["args"]) for t in f["tests"]), "public checks")
        specs[f["name"]] = f
    require(all(set(f["uses"]) <= specs.keys() for f in functions), "unknown prerequisite")
    tuple(TopologicalSorter({k: f["uses"] for k, f in specs.items()}).static_order())
    return specs


def proposal(specs, request, issue):
    def obj(**kw):
        return dict(type="object", properties=kw, required=list(kw), additionalProperties=False)
    # The plan selects an algorithm and where each step reads its input.
    steps = {}
    for name, f in specs.items():
        choices = [n for n in specs if n != name] if f["uses"] else ["(input)"]
        if len(f["uses"]) > 1:
            choices.append(",".join(f["uses"]))
        steps[name] = obj(needs=dict(type="string", enum=choices), approach=dict(type="string"),
                          attempts=dict(type="integer", enum=[2, 3]))
    schema = obj(steps=obj(**steps), gate=dict(type="string", enum=["inspect"]))
    brief = [{k: v for k, v in f.items() if k != "tests"} for f in specs.values()]
    text = ("Plan this Python module as a dependency graph. For each function, write needs "
            "as (input) for empty uses, otherwise the function names in uses joined with commas. "
            "Suggest an algorithm in up to 8 words without imports. Allow 2 or 3 attempts per step. Final gate inspect. JSON only.\n"
            + request + "\n" + json.dumps(brief, ensure_ascii=False))
    if issue:
        text += "\nCorrect the last plan error: " + issue
    return dict(format="json", text=text, schema=schema)


def acceptance(order):
    return ["signature", "output fields" if "interface" in order else "dependencies",
            "pure Python", "all public tests"]


def external_functions(order):
    if "interface" in order:
        return [reports.public(order, identifier)]
    return order["functions"]


def intake(order, request):
    if type(order) is dict and "interface" in order:
        order = dict(request=order["request"], functions=external_functions(order))
    return compile_order(order, request)


def select(route, api):
    if route == "auto":
        return "single" if api is not None else "e5"
    allowed = ("single", "partition") if api is not None else ("e5", "compiled")
    require(route in allowed, "incompatible design policy")
    return route


def validate(plan, specs, bank, spent, *, compiled=False):
    require(type(plan) is dict and plan.keys() == {"steps", "gate"} and plan["gate"] == "inspect"
            and type(plan["steps"]) is dict and plan["steps"].keys() == specs.keys(), "coverage or gate")
    for role, need in (("L1", INFER), ("L1", TEST), ("QA", QA)):
        require(bank.eligible(need, role, 1), "required equipment")
    require(spent+len(specs) <= LIMITS["calls"] and len(specs)+1 <= LIMITS["tools"], "capacity")
    steps = {}
    for n, f in specs.items():
        row = plan["steps"][n]
        require(type(row) is dict and row.keys() == {"needs", "approach", "attempts"}, "step fields")
        require(type(row["attempts"]) is int and row["attempts"] in (2, 3), "attempt ceiling")
        expected = ",".join(f["uses"]) or "(input)"
        require(row["needs"] == expected, "for "+n+" set needs to "+expected)
        require(type(row["approach"]) is str and (row["approach"] == "" if compiled else
                0 < len(row["approach"].strip()) <= 240)
                and "<|" not in row["approach"], "invalid approach")
        steps[n] = dict(op="generate", role="L1", contract=version(f), deps=f["uses"],
                        approach=row["approach"], attempts=row["attempts"], allowed=["test"])
    steps["qa"] = dict(op="inspect-code", role="QA", deps=list(steps))
    return steps


def schedule(steps):
    return list(TopologicalSorter({k: s["deps"] for k, s in steps.items()}).static_order())


def prompt(route, request, specs, api, issue):
    if route == "partition":
        return grouping.proposal(request, reports.brief(api), api["fields"], issue)
    return proposal(specs, request, issue)


def approve(route, plan, specs, api, bank, spent):
    """Derive executable contracts exclusively from G1 and the bounded decision."""
    require(route == select(route, api), "unresolved design policy")
    sampling = route in ("partition", "e5")
    require((1 <= spent <= 2) if sampling else (spent == 0 and plan is None),
            "design call budget")
    extra = {}
    if route == "partition":
        groups = grouping.groups(plan, api["fields"])
        parts = reports.parts(api, groups)
        extra["parts"] = parts
        extra["adapter"] = reports.adapter(api, parts)
        specs = parts
    if route == "e5":
        steps = validate(plan, specs, bank, spent)
    else:
        rows = {name: dict(needs=",".join(f["uses"]) or "(input)", approach="", attempts=3)
                for name, f in specs.items()}
        steps = validate(dict(steps=rows, gate="inspect"), specs, bank, spent, compiled=True)
    if route == "partition":
        steps["compose"] = dict(op="compose", role="L1", deps=list(parts),
                                contract=version([api, extra["adapter"]]), device="dict-join-v1")
        steps["qa"]["deps"] = ["compose"]
    order = schedule(steps)
    require(order[-1] == "qa" and set(order) == steps.keys(), "unresolved graph")
    return dict(route=route, steps=steps, schedule=order, proposal=plan, workers=1,
                gates=["local", "qa", "evidence", "permit"], inventory=bank.inventory(), **extra)


def design(meter, request, specs, route="e5", api=None):
    issue = ""
    for _ in range(2):
        raw = None
        if route in ("e5", "partition"):
            raw = meter.complete("L3", "plan", prompt(route, request, specs, api, issue), 220)
        try:
            plan = decode(raw.encode()) if raw is not None else None
            approved = approve(route, plan, specs, api, meter.bank, meter.totals["calls"])
        except (Halt, ValueError, TypeError) as exc:
            issue = str(exc)[:120]
            meter.totals["rejected"] += 1
            meter.log.send("observation", "L3", "L3", "PlanRejected", reason=issue)
            if raw is None:
                raise
            continue
        meter.totals["plan_ok"] = True
        return approved
    raise Halt("plan rejected twice", "Exhausted")
