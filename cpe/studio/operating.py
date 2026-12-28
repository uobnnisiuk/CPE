"""Research-only instruction contrasts. No order content, answers or tool permissions."""
from ..resources import Device, Need
from . import alternate178

RESERVE = Device("z3-warm-simple/1", Need("solve", "smt", "smtlib/1", "recovery/1", "production"),
                 frozenset({"L1"}), alternate178.run)

TRAIT = "You are imaginative, independent-minded, meticulous, emotionally steady and intellectually curious."
EXECUTION = "You are methodical, independent-minded, meticulous, emotionally steady and highly disciplined."
WORK = {
    "roles": "Identify each quantity and its scope. Check that every relationship follows from the sources.",
    "constraints": "Check the notes against the sources. Encode the supported relationships exactly, without omissions.",
    "repair": "Apply the specified method literally. Check that each actual operation implements that method.",
}


SCOPE = {
    "roles": ("For any conditional rule derive what it affects, when it triggers, how often, "
              "and whether it adds to or replaces a normal term. Preserve unaffected terms."),
    "constraints": ("Recheck scope against the sources. For each conditional effect encode both "
                    "branches, using the state at the trigger. Keep all unaffected relationships."),
}


def condition(style, step, message):
    if step not in WORK or style in ("plain", "free", "visible", "probe", "joint", "compact", "unit", "witness"):
        return message
    if style in ("scope","reuse","fresh","forward","clauses","contrast","predict"):
        return dict(message,text=SCOPE[step]+"\n"+message["text"]) if step in SCOPE else message
    prefix = {"work": WORK[step], "trait": TRAIT, "phase": TRAIT if step=="roles" else EXECUTION}[style]
    return dict(message, text=prefix+"\n"+message["text"])
