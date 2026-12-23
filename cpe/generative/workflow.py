"""Agent work, defect-directed rework, and graph scheduling."""
from dataclasses import asdict
import json

from ..orders.harness import Work
from ..plant import Halt, require, version
from .equipment import LIMITS, passes
from . import quality, software

RULES = ("Return Python 3 code only. Your code block requests a run of the public test tool. "
         "Implement exactly the listed functions with their exact argument names. No imports, "
         "annotations, file access, printing, global code, tests or extra functions. "
         "Use plain builtins. Do not mutate inputs. Each 'uses' lists mandatory direct calls. Generalize beyond examples.")


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def context(request, targets, parents, approach, feedback, policy="prefix-v1"):
    prompt = RULES + "\nGoal: " + request + "\nImplement: " + compact(targets)
    if parents:
        prompt += "\nAlready implemented. Call these, do not repeat them:\n" + parents
    if approach:
        prompt += "\nPlanning suggestion (check against specification): " + approach
    if feedback:
        prompt += "\nPrevious attempt:\n" + feedback["source"]
        prompt += "\nPublic test feedback: " + compact(feedback["errors"])
        if any("direct dependencies" in e for e in feedback["errors"]):
            prompt += "\nCall every required helper explicitly, with parentheses in a loop. Do not pass the helper as a callback or redefine it."
        prompt += "\nCorrect the defect. Return the complete replacement for the requested functions."
    signatures = ["def " + f["name"] + "(" + ", ".join(f["args"]) + "):" for f in targets]
    prompt += "\nWrite these function definitions. Start with the first def line.\n" + "\n".join(signatures)
    message = dict(format="python", text=prompt)
    if policy == "bound-v2":
        require(len(targets) == 1, "one bound interface")
        message["start"] = signatures[0] + "\n"
    return message


def join(parts):
    return "\n\n".join(p.strip() for p in parts if p.strip()).strip()+"\n"


def extract(raw, prefix, policy="bound-v2"):
    # Remove only a byte-identical echo of the locked parent, never edit a body.
    code = raw.strip()+"\n"
    if prefix and code.startswith(prefix+"\n"):
        code = code[len(prefix):].lstrip("\n")
    elif prefix and policy == "bound-v2" and code.endswith("\n\n"+prefix):
        code = code[:-len(prefix)].rstrip("\n")+"\n"
    return code


def assess(result, validation, code, prior, trial, limit, parents):
    observation = software.observe(result, validation, code)
    decision = quality.decide(observation, prior, trial, limit, parents, retain={"boundary"})
    return observation, decision


def repair_message(request, spec, prefix, observation, decision, feedback):
    if decision["action"] == "revise":
        return context(request, [spec], prefix, "", feedback, "bound-v2")
    return software.revision(request, spec, prefix, observation, decision["action"], RULES)


def work(meter, request, targets, parents, approach, node, first, *, flat=False, limit=3, policy="bound-v2"):
    db, s = meter.log, meter.totals
    validation = [f for f, _ in parents] + targets
    prefix = join(code for _, code in parents) if parents else ""
    limit = LIMITS["calls"] if flat else limit
    contract = Work(node, "generate", version([targets, prefix]), limit)
    if not flat:
        db.send("control", "L2", "L1", "work", **asdict(contract))
    adaptive = not flat and meter.loop == "e5"
    require(not adaptive or policy == "bound-v2", "unsupported repair contract")
    parent_refs = {f["name"]: version(src) for f, src in parents}
    observation, decision = None, None
    feedback, last = None, None
    for trial in range(1, limit+1):
        if feedback:
            s["repairs"] += 1
            if parents:
                s["reused"] += len(parents)
            db.send("control", "L1", "L1", "Repair", **feedback["command"])
        if adaptive and feedback:
            msg = repair_message(request, targets[0], prefix, observation, decision, feedback)
        else:
            msg = context(request, targets, prefix, approach, feedback,
                          "prefix-v1" if flat else policy)
        response = meter.complete("L1", node, msg, 520)
        code = extract(msg.get("start", "") + response, prefix, policy)
        first.setdefault(node, code)
        candidate = join([prefix, code])
        db.send("data", "L0", "L1", "Generated", node=node, trial=trial,
                output=version(code), candidate=version(candidate))
        # A code block can propose only the local test operation.
        require(len(candidate.encode()) <= 24000 and "<|" not in code, "invalid action")
        result = meter.test(node, candidate, validation)
        ok = passes(result, validation)
        if adaptive and (ok or result.get("verdict") == "Fail"):
            observation, decision = assess(result, validation, code, observation,
                                           trial, limit, parent_refs)
            db.send("observation", "L1", "L1", "Assessment", observation=observation, decision=decision)
        if ok:
            if not flat:
                with meter.guard.commit("L1", "accept-"+node):
                    db.send("observation", "L1", "L2", "StageAccepted", node=node,
                            target=version(code), trial=trial)
            return code
        require(result.get("verdict") == "Fail" and result.get("errors"), "public test unavailable")
        signature = version(result["errors"])
        db.send("observation", "L1", "L1", "Defect", node=node, result=result, trial=trial)
        if adaptive:
            action = decision["action"]
            if action in ("refer-parent", "limit", "stalled"):
                db.send("observation", "L1", "L2", "Escalate", node=node, cause=action,
                        inspect_parents=list(parent_refs), record=version(decision))
                raise Halt("repair "+action, "Blocked" if action == "refer-parent" else "Exhausted")
            feedback = dict(source=code, errors=result["errors"][:4],
                            command=quality.command(observation, decision, code, prefix))
        else:
            if not flat and signature == last:
                raise Halt("same unresolved defect", "Exhausted")
            last = signature
            errors = result["errors"][:4]
            feedback = dict(source=code, errors=errors, command=dict(
                node=node, previous=version(code), defects=errors, reuse=version(prefix)))
    raise Halt("work attempts", "Exhausted")


def assemble(plan, parts):
    return join([*parts.values(), plan.get("adapter", "")])


def composition(plan, parts):
    return dict(output=version(assemble(plan, parts)), device="dict-join-v1",
                parents={name: version(code) for name, code in parts.items()})


def supervise(meter, request, specs, plan, states, first):
    accepted, lineage = {}, {}
    approved = meter.log.objects["g2"]
    for node in plan["schedule"]:
        meter.log.verify()
        require(approved == version(dict(g1=meter.log.objects["g1"], **plan)),
                "changed graph")
        step = plan["steps"][node]
        require(all(states.get(n) == "Accepted" for n in step["deps"]), "dependency")
        require(node not in states and all(lineage[n]["output"] == version(code)
                for n, code in accepted.items()), "stale dependency")
        states[node] = "Running"
        if node == "qa":
            break
        if step["op"] == "compose":
            require(step["deps"] == list(accepted) and accepted.keys() == specs.keys()
                    and step["device"] == "dict-join-v1", "unresolved assembly")
            lineage[node] = composition(plan, accepted)
            meter.log.send("observation", "L1", "L2", "Composed", **lineage[node])
            states[node] = "Accepted"
            continue
        require(step["op"] == "generate" and step["contract"] == version(specs[node])
                and step["deps"] == specs[node]["uses"], "changed work contract")
        # Include transitive dependencies in dependency order for testing.
        needed = set(step["deps"])
        for name in reversed(accepted):
            if name in needed:
                needed.update(specs[name]["uses"])
        parents = [(specs[n], accepted[n]) for n in accepted if n in needed]
        code = work(meter, request, [specs[node]], parents, step["approach"], node, first,
                    limit=step["attempts"], policy=plan["normalization"])
        lineage[node] = dict(output=version(code), call=meter.totals["calls"],
                             parents={n: version(accepted[n]) for n in step["deps"]})
        accepted[node] = code
        states[node] = "Accepted"
    require(accepted.keys() == specs.keys(), "incomplete module")
    return assemble(plan, accepted), lineage


def baseline(meter, request, specs, first):
    """Flat agent with complete instructions, editable module, tool and error history."""
    return work(meter, request, list(specs.values()), [], "", "module", first, flat=True)
