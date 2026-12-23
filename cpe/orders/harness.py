"""L1 binds a single work contract. Only the selected operation receives arguments."""
from copy import deepcopy
from dataclasses import dataclass

from ..plant import Halt, require, version


@dataclass(frozen=True)
class Work:
    node: str
    operation: str
    inputs: str
    limit: int


def arguments(step, files, contract, values):
    args = [values[parent] for parent in step["deps"]]
    for field in step["fields"]:
        if isinstance(field, str) and field.startswith("@"):
            args.append(files[contract[field[1:]]])
        elif isinstance(field, str) and field.startswith("$"):
            args.append(contract[field[1:]])
        else:
            args.append(field)
    return args


def propose(work, choices, feedback):
    """Deterministic agent policy. No access to the controller, ledger or QA."""
    return choices[0]


def execute(db, xri, work, args, evaluate, agent, stats):
    tried = set()
    feedback = None
    for attempt in range(1, work.limit+1):
        choices = tuple(k for k in xri.choices("L1", work.operation) if k not in tried)
        require(choices, "no qualified alternative")
        selected = agent(work, choices, feedback)
        require(type(selected) is str and selected in choices, "agent outside contract")
        require(version(args) == work.inputs, "stale work")
        tried.add(selected)
        db.send("control", "L1", "L1", "Agent", node=work.node, attempt=attempt,
                device=selected, input=work.inputs, feedback=feedback)
        stats["attempts"] += 1
        # A composite operation may reserve child calls before returning.
        reserved = xri.guard.calls + 1
        try:
            result = xri.perform("L1", work.operation, work.node, *deepcopy(args), selected=selected)
        except TimeoutError:
            loop, feedback, counter = "Recovery", "timeout", "recoveries"
        except ValueError as exc:
            raise Halt("invalid source at " + work.node + ": " + str(exc)[:120]) from exc
        else:
            target = version(result)
            db.send("data", "L0", "L1", "Generated", node=work.node, target=target)
            try:
                evaluate(deepcopy(result))
            except (Halt, ValueError, TypeError, LookupError) as exc:
                stats["defects"] += 1
                feedback = str(exc)[:120] if isinstance(exc, Halt) else type(exc).__name__
                loop, counter = "Repair", "rework"
            else:
                with xri.guard.commit("L1", "accept-" + work.node):
                    db.send("observation", "L1", "L2", "StageAccepted", node=work.node,
                            target=target, call=xri.guard.calls, device=selected)
                return result, selected, reserved
        db.send("observation", "L1", "L2", "Rejected", node=work.node, cause=feedback,
                loop=loop, call=xri.guard.calls, device=selected)
        if attempt == work.limit:
            raise Halt("attempt limit " + work.node, "Exhausted")
        require(set(xri.choices("L1", work.operation))-tried, "no qualified alternative")
        stats[counter] += 1
        db.send("control", "L1", "L1", loop, node=work.node, exclude=selected,
                attempt=attempt, cause=feedback)
