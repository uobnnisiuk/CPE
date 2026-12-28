"""Order-local use tests for concrete assignments. Never a release decision."""
from . import design, ground, instruments as io, operating


def request(order, prompt, trait=False):
    """Derive the experiment without exposing solver notes, witnesses or history."""
    task = ("Implement probe(xs) for ANY proposed design, not a search. Input xs contains "
            "the proposed integers for "+io.compact(order["fields"])+" in that exact order. "
            "From the original sources, replay using the proposal. Compute actual consequences "
            "in order, including any applicable exceptions at their stated scope. Compare "
            "them with the proposed fields and requirements. Return a nonempty flat dict "
            "of short condition names to Python booleans (True if met). Check all bounds "
            "and relationships. Keep the same keys for every proposal. Only write the "
            "indented body.")
    text = prompt(order,"probe",[],{},task).replace("with xs=[]","with xs in field order",1)
    return dict(format="python",start=ground.HEADER,
                text=((operating.EXECUTION+"\n" if trait else "")+text).replace("<|","< |"))


def choices(order, text, result):
    """Canonicalize by name, rejecting partial or out-of-contract offers."""
    from ..plant import encode
    options = {"current":design.read_design(order,text)}
    if result.get("status")=="sat":
        for name in ("model","alternative"):
            options[name] = design.read_design(order,encode(result.get(name)).decode())
    return {k:v for k,v in options.items() if v}


def decide(checks):
    """Keep a supported current product. Do not count missing evidence as a rejection."""
    if not checks:
        return None
    if checks.get("current") and all(checks["current"].values()):
        return "current"
    first = next(iter(checks.values()))
    if not first or any(not row or row.keys()!=first.keys() for row in checks.values()):
        return None
    return next((k for k,row in checks.items() if all(row.values())), "none")
