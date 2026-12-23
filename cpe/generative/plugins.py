"""Installation policy. No module names, callables or settings from orders."""
from dataclasses import asdict, dataclass
from importlib import metadata, util
from copy import deepcopy

from ..plant import Halt, require
from . import external_graph, portfolio, rollouts


@dataclass(frozen=True)
class Selection:
    harness: str = "whole"
    optimizer: str = "standard"
    graph: str = "serial"


CONDENSED = frozenset({"compact", "literal", "formula", "plain", "example", "clean"})
TRANSFER = frozenset({"reuse", "compose"})
SYNTHESIS = frozenset({"synthesis", "replan", "menu"}) | TRANSFER
SINGLE_ONLY = SYNTHESIS | CONDENSED | {"recast"}

# id -> (slot, build, capability, permission)
REGISTRY = {
    "compose": ("harness", "1", "one verified join before residual design", "select"),
    "reuse": ("harness", "1", "qualified partial graphs plus residual design", "select"),
    "menu": ("harness", "1", "select from typed alternatives", "select"),
    "replan": ("harness", "1", "example-guided graph revision", "propose terms or select"),
    "synthesis": ("harness", "1", "typed dataflow proposal", "propose terms"),
    "clean": ("harness", "1", "plain with bounded suite-comment normalization", "context"),
    "plain": ("harness", "1", "comment-free implementation and per-field feedback", "context"),
    "example": ("harness", "1", "worked example and fresh repair", "context"),
    "formula": ("harness", "1", "structured expressions over a shared series", "context"),
    "literal": ("harness", "1", "direct evaluation on a finite domain", "context"),
    "recast": ("harness", "1", "re-express a failed work contract once", "context"),
    "compact": ("harness", "1", "single public function, compact examples", "context"),
    "whole": ("harness", "e6", "full function", "context"),
    "aider": ("harness", "0.86.1+cpe1", "exact line edit on value repair", "context"),
    "standard": ("optimizer", "e6", "example progress", "request repair"),
    "sample": ("optimizer", "1", "DSPy independent candidates", "request candidate"),
    "guide": ("optimizer", "1", "DSPy selection then directed repair", "request candidate"),
    "field": ("optimizer", "1", "keep partial dictionaries", "request repair"),
    "serial": ("graph", "e6", "approved sequence", "visit ready step"),
    "networkx": ("graph", "1", "DAG ready set", "visit ready step"),
}


def contest(choice):
    return choice.optimizer in {"sample", "guide"}


def manifest(choice):
    require(type(choice) is Selection, "installation type")
    rows = {}
    for slot, key in asdict(choice).items():
        require(type(key) is str and key in REGISTRY and REGISTRY[key][0] == slot, "plugin slot")
        _, build, capability, permission = REGISTRY[key]
        rows[slot] = dict(id=key, build=build, capability=capability, permission=permission,
                          status="default" if key == getattr(Selection(), slot) else "research")
    if choice.harness in SYNTHESIS:
        require(choice.graph == "serial", "compiler requires serial execution")
    if choice.harness in SINGLE_ONLY:
        require(choice.optimizer == "standard", "incompatible compact loop")
        rows["harness"].update(route="single", policy="bound-v2")
    if contest(choice):
        require(choice.harness == "whole", "incompatible candidate harness")
        rows["optimizer"].update(dependency=["dspy", rollouts.RELEASE], library=rollouts.SOURCE,
                                 route="single", threshold=1, batch=portfolio.batch(choice.optimizer),
                                 temperatures=list(portfolio.TEMPERATURES))
    if choice.optimizer == "field":
        rows["optimizer"]["dependency"] = ["tenacity", "9.1.2"]
    if choice.graph == "networkx":
        rows["graph"]["dependency"] = list(external_graph.dependency())
    return dict(contract="generation/v1", slots=rows, workers=1, extra_inferences=0)


def restore(record):
    choice = Selection(**{slot: row["id"] for slot, row in record["slots"].items()})
    require(record == manifest(choice), "plugin binding")
    return choice


def ready(choice):
    record = manifest(choice)
    try:
        if contest(choice):
            rollouts.load()
        if choice.optimizer == "field":
            pkg, release = record["slots"]["optimizer"]["dependency"]
            dist = metadata.distribution(pkg)
            spec = util.find_spec(pkg)
            require(dist.version == release and spec and
                    spec.origin == str(dist.locate_file("tenacity/__init__.py")), "tenacity version")
            from tenacity import Retrying, retry_if_result, stop_after_attempt, wait_none
        if choice.graph == "networkx":
            external_graph.check()
    except (ImportError, ValueError, RuntimeError, OSError) as exc:
        raise Halt("plugin unavailable") from exc
    return record


def run_graph(choice, plan, visit):
    # The engine receives no ledger, model, gate or mutable authority.
    order = plan["schedule"]
    cursor = 0

    def dispatch(node):
        nonlocal cursor
        require(cursor < len(order) and order[cursor] == node, "unauthorized visit")
        visit(node)
        cursor += 1

    if choice.graph == "networkx":
        external_graph.execute(deepcopy(plan["steps"]), list(order), dispatch)
    else:
        for node in order:
            dispatch(node)
    require(cursor == len(order), "incomplete graph")


def trials(choice, limit, attempt):
    """Exactly one driver. None means an L1-authorized repair remains."""
    require(not contest(choice), "wrong driver")
    if choice.optimizer == "field":
        from tenacity import Retrying, retry_if_result, stop_after_attempt, wait_none

        def exhausted(state):
            raise Halt("work attempts", "Exhausted")

        return Retrying(retry=retry_if_result(lambda result: result is None),
                        stop=stop_after_attempt(limit), wait=wait_none(),
                        retry_error_callback=exhausted)(attempt)
    for _ in range(limit):
        result = attempt()
        if result is not None:
            return result
    raise Halt("work attempts", "Exhausted")
