"""Check recorded inferences rather than attempting stochastic replay."""
from types import SimpleNamespace
from ..plant import audit, decode, digest, read, require, version
from ..orders.runtime import unpack_product
from .equipment import LIMITS, inspect, install, passes
from . import planning, plugins, relations
from .workflow import assemble, composition
from .history import validate_history


def check(path, pins, request, profile):
    def get(key):
        return decode(read(path/(key+".json")))

    stats = get("summary")
    order = decode(pins.raw["order"])
    specs = planning.intake(order, request)
    functions = list(specs.values())
    api = order.get("interface")
    require(stats["arm"] == "B" and stats["status"] == "Delivered"
            and stats["attachment"] == pins.hashes["order"]
            and stats["profile"] == version(profile), "run binding")
    obj, a, b, c = (get(k) for k in ("objective", "g1", "g2", "g3"))
    require(obj == dict(goal="checked local solution.py", value=1, limits=LIMITS, seed=stats["seed"],
                        equipment=profile) and a["inputs"] == pins.hashes and a["request"] == request
            and a["functions"] == functions and a["products"] == ["solution.py"]
            and a["ac"] == relations.criteria(pins)
            and a["parent"] == version(obj) and b["g1"] == version(a)
            and c["g2"] == version(b), "contract binding")
    choice = plugins.restore(b["plugins"])
    if "routing" in pins.raw:
        from .dispatch import authorize
        authorize(pins, choice, profile, stats["seed"])
        require(b["quality_loop"] == "e5" and b["normalization"] == "bound-v2"
                and b["route"] == ("single" if choice.harness == "whole" else "synthesis"),
                "wrong dispatch controller")
    compiled = choice.harness in plugins.SYNTHESIS
    if not compiled:
        bank = install(SimpleNamespace(profile=profile, generate=None), b["quality_loop"], api is not None)
        approved = planning.approve(b["route"], b["proposal"], specs, api, bank, stats["plan_calls"])
        approved = relations.bind(approved, pins)
        require(version(b) == version(dict(g1=version(a), normalization=b["normalization"],
                quality_loop=b["quality_loop"], plugins=b["plugins"], **approved)), "invalid plan")
        steps = approved["steps"]
        specs = approved.get("parts", specs)
        require(get("instance") == dict(id=path.name, nodes=dict.fromkeys(steps, "Accepted"),
                                         g2=version(b)), "instance")
    events = [decode(line) for line in read(path/"events.jsonl").splitlines()]
    for i, e in enumerate(events, 1):
        require(e["run"] == path.name and e["seq"] == i, "event id")
    def matches(name):
        return [e["details"] for e in events if e["event"] == name]
    reqs = [e for e in events if e["channel"] == "resource"]
    replies = [e for e in events if e["sender"] == "XRI"]
    usage, tests = matches("Inference"), matches("Tested")
    lowerings = matches("Lowered") + matches("Alternatives") + matches("Matched") if compiled else []
    require(len(usage) == stats["calls"] <= LIMITS["calls"] and
            len(tests) == stats["tools"] <= LIMITS["tools"] and
            len(reqs) == len(replies) == len(usage)+len(tests)+len(lowerings), "meter")
    last = 0
    for i, (q, r) in enumerate(zip(reqs, replies), 1):
        require(r["event"] in ("Inference", "Tested", "Lowered", "Alternatives", "Matched") and r["channel"] == "observation",
                "resource observation")
        node = r["details"]["node"]
        if r["event"] == "Matched":
            actor, op = "L3", "match"
        elif r["event"] == "Alternatives":
            actor, op = "L3", "synthesize"
        elif r["event"] == "Lowered":
            actor, op = "L1", "lower"
        elif r["event"] == "Inference":
            actor, op = ("L3" if node == "plan" else "L1"), "generate"
        else:
            actor, op = ("QA", "inspect-code") if node == "qa" else ("L1", "test")
        require(last < q["seq"] < r["seq"] and q["sender"] == r["to"] == actor
                and q["to"] == "XRI" and q["event"] == op
                and q["details"]["call"] == r["details"]["call"] == i, "resource pair")
        last = r["seq"]
    for rows, field in ((usage, "inference_ns"), (tests, "test_ns")):
        require(all(type(row.get("elapsed_ns")) is int and row["elapsed_ns"] >= 0 for row in rows)
                and type(stats.get(field)) is int
                and sum(row["elapsed_ns"] for row in rows) == stats[field], "meter duration")
    require(stats["inference_ns"] + stats["test_ns"] <= LIMITS["seconds"] * 10**9, "time budget")
    counts = [0, 0]
    for i, u in enumerate(usage):
        require(u["number"] == i+1 and u["seed"] == stats["seed"]+i
                and u["device"] == profile["id"], "generation identity")
        cap = 220 if u["node"] == "plan" else profile.get("service", {}).get("generation", 520)
        require(0 <= u.get("maximum", 0) <= cap and
                0 <= u.get("count", 0) <= LIMITS["context"] - u.get("maximum", 0), "allocation")
        if u["state"] == "ok":
            r = u["response"]
            require(u["count"] == r["input"] and 0 <= r["output"] <= u["maximum"]
                    and u["seed"] == r["seed"], "usage")
            counts[0] += r["input"]
            counts[1] += r["output"]
        else:
            require(u["state"] == "fault", "unresolved")
            counts[0] += u.get("count", 0)
            counts[1] += u.get("maximum", 0)
    require(counts == [stats["input_tokens"], stats["output_tokens"]]
            and sum(counts) <= LIMITS["tokens"] and counts[1] <= LIMITS["output"], "budget")
    if compiled:
        from .witness import reconstruct
        expected, approvals = reconstruct(path, pins, profile, events, stats, specs, a, b, c, choice)
    else:
        plans = [u for u in usage if u["node"] == "plan"]
        require(len(plans) == stats["plan_calls"] and
                (not plans or decode(plans[-1]["response"]["text"].encode()) == b["proposal"]), "plan output")
        policy = b["normalization"]
        require(policy in {"prefix-v1", "bound-v2"} and len(plans) <= 2, "production policy")
        generated, numbers = validate_history(path, events, stats, specs, request, b, policy, api)
        made, accepted = {}, matches("StageAccepted")
        require([r["node"] for r in accepted] == [n for n in b["schedule"] if n in specs]
                and c["lineage"].keys() == steps.keys()-{"qa"}, "stages")
        for r in accepted:
            node = r["node"]
            row = c["lineage"][node]
            require(type(row["call"]) is int and row["call"] == numbers[node] > 0,
                    "wrong generation call")
            u = usage[row["call"]-1]
            code = generated[node]
            require(u["state"] == "ok" and node == u["node"] and r["target"] == row["output"] == version(code)
                    and row["parents"] == {k: version(made[k]) for k in steps[node]["deps"]},
                    "lineage")
            local = [x for x in matches("Tested") if x["node"] == node]
            require(len(local) == r["trial"] <= steps[node]["attempts"]
                    and local[-1]["result"]["verdict"] == "Pass", "stage result")
            made[node] = code
        if "parts" in approved:
            record = composition(approved, made)
            require(c["lineage"]["compose"] == record and matches("Composed") == [record],
                    "assembly binding")
        expected = assemble(approved, made)
        approvals = [("GOV", "L1", "accept-"+n) for n in made]
    blob = read(path/"delivery.zip")
    code = unpack_product(blob, c["artifacts"])["solution.py"]
    require(c["artifacts"].keys() == {"solution.py"} and code == expected, "integration")
    evidence, gate, permit = get("evidence"), get("gate"), get("permit")
    target, pkg = version(c["artifacts"]), digest(blob)
    functions = relations.inspection(pins)
    # Only the independent inspection of this integrated product may open the gate.
    phases = {
        "g3": ("data", "L1", "DB"),
        "Produced": ("observation", "L2", "L3"),
        "inspect": ("control", "L2", "QA"),
        "inspect-code": ("resource", "QA", "XRI"),
        "Tested": ("observation", "XRI", "QA"),
        "Inspected": ("observation", "QA", "L2"),
        "evidence": ("data", "QA", "DB"),
        "gate": ("data", "QA", "DB"),
        "ProductAccepted": ("control", "QA", "L2"),
        "permit": ("data", "Release", "DB"),
        "Permitted": ("governance", "Release", "Dispatch"),
        "Delivered": ("data", "Dispatch", "Owner"),
    }
    actual = [(e["event"], (e["channel"], e["sender"], e["to"])) for e in events
              if e["event"] in phases and (e["event"] != "Tested" or e["details"]["node"] == "qa")]
    require(actual == list(phases.items()) and tests[-1]["node"] == "qa"
            and matches("Produced") == matches("inspect") == [dict(target=target)]
            and matches("Inspected") == [dict(pass_all=True, target=target)]
            and matches("ProductAccepted") == [gate] and matches("Permitted") == [dict(permit=version(permit))]
            and matches("Delivered") == [dict(package=pkg)], "dispatch order")
    verify = tests[-1]
    require(verify["device"] == ("isolated-api-v1" if api else "isolated-qa-v1") and verify["target"] == version(code)
            and verify["cases"] == version(functions) and passes(verify["result"], functions)
            and evidence == dict(g1=version(a), g3=version(c), target=target, package=pkg,
                                  inspector=pins.hashes["generative/worker.py"], result=verify["result"],
                                  checks=verify["cases"])
            and gate == dict(evidence=version(evidence), target=target, package=pkg)
            and permit == dict(gate=version(gate), package=pkg), "approval chain")
    auth = [(e["sender"], e["to"], e["details"]["action"]) for e in events if e["event"] == "authorized"]
    require(auth == approvals + [
        ("GOV", "L1", "integrate"), ("GOV", "QA", "accept"), ("GOV", "Release", "authorize"),
        ("GOV", "Dispatch", "provide")], "authorization")
    return code


def verify(path, attachment, request, assurance=None, stock=None, routing=None):
    from .runtime import Inputs
    from .llama import approved
    pins = Inputs(attachment, assurance, stock, routing)
    manifest = audit(path)
    profile = approved(decode(read(path/"objective.json"))["equipment"])
    code = check(path, pins, request, profile)
    order = decode(pins.raw["order"])
    tests = relations.inspection(pins)
    require(passes(inspect(code, tests, external="interface" in order), tests), "public replay")
    pins.check()
    require(audit(path) == manifest, "changed during verify")
    return dict(run=path.name, package=manifest["delivery.zip"], status="Verified")
