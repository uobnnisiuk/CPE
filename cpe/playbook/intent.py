"""Use the model to assign means to ends. Resolve only unique supporting links."""
from collections import defaultdict
import json

from ..plant import require
from ..resources import Device, Need
from . import causal, problem as p


BOARD = Need("explain-options", "relations", "means/1", "optimistic", "production")
LINK = Need("link-commitments", "relations", "bindings/1", "closure", "production")


def phases(order):
    yield p.PREP, order["handoff"], [], []
    for c in order["cases"]:
        yield c["id"], c["goal"], c["avoid"], c["signal"]


def board(order):
    """Positive and negative obligations. No enumeration of complete plans."""
    hints = causal.probe(order)
    index = {a["id"]: a for a in order["actions"]}
    questions = {}
    sources = {}
    for n, (slot, goals, forbidden, signal) in enumerate(phases(order)):
        candidates = hints["menus"][slot]
        facts = set(order["initial"]) | set(signal)
        if n:
            facts.update(order["handoff"])
        providers = defaultdict(list)
        used = set()
        for name in candidates:
            a = index[name]
            used.update(a["needs"])
            for fact in a["adds"]:
                providers[fact].append(name)
            for fact in a["drops"]:
                providers["-"+fact].append(name)
        sources[slot] = dict(providers)
        # Model decisions are needed for competing means, including upstream
        # resources. Never ask a model to echo a single forced option.
        claims = [x for x in goals if x not in facts]
        claims += ["-"+x for x in forbidden if x in facts]
        claims += sorted(k for k, v in providers.items() if len(v) > 1 and k not in claims
                         and (k in used or (k.startswith("-") and k[1:] in forbidden)))
        for k in claims:
            choices = providers.get(k)
            if choices and len(choices) > 1:
                label = f'{n}_' + ("remove_"+k[1:] if k.startswith("-") else "make_"+k)
                questions[label] = dict(slot=slot, target=k, options=choices)
    return dict(**hints, questions=questions, sources=sources)


def context(order, hints, last, attempt):
    by_id = {a["id"]: a for a in order["actions"]}
    lines = [order["request"],
             "Choose a consistent method for each listed condition. Solve the shared tradeoffs.",
             f"Start with {','.join(order['initial'])}. Budget {order['budget']} per path.",
             "Facts persist. Each path runs shared prep then ONE possible outcome. No repeats.",
             "The tool links prerequisites, but cannot change your choices.",
             "Do not use up anything in prep that a later choice needs.",
             "One action can satisfy multiple conditions. Select it for all of them if economical."]
    for i, (slot, goals, avoid, signal) in enumerate(phases(order)):
        head = "before reveal" if not i else "after prep + "+",".join(signal)
        lines.append(f"Phase {i} {slot} ({head}): need {','.join(goals)}. Forbid {','.join(avoid) or 'none'}.")
        for name in hints["menus"][slot]:
            a = by_id[name]
            risk = hints["shared_risks"].get(name, []) if not i else []
            lines.append(f"{name} requires {','.join(a['needs']) or '-'} produces {','.join(a['adds'])} "
                         f"consumes {','.join(a['drops']) or '-'} cost {a['cost']}" +
                         (" WARNING needed later: "+",".join(risk) if risk else ""))
    fields = {}
    for name, question in hints["questions"].items():
        choices = question["options"]
        fields[name] = dict(type="string", enum=choices)
        if len(choices) > 1:
            lines.append(name+" choose one: "+" or ".join(choices))
    defects = {k: r["defect"] for k, r in last["observations"].items() if r["defect"]}
    lines.append("Previous failure: "+json.dumps(defects, separators=(",", ":")))
    if attempt > 1:
        lines.append("Failed plan: "+json.dumps(last["proposed"], separators=(",", ":")))
        lines.append("Change the competing choice responsible for the conflict, even in prep.")
    lines.append("Return the method assignments as JSON.")
    return dict(format="json", text="\n".join(lines), schema=dict(type="object",
                required=list(fields), properties=fields, additionalProperties=False))


def validate(hints, answers):
    fields = hints["questions"]
    require(type(answers) is dict and fields.keys() == answers.keys()
            and all(type(v) is str and v in fields[k]["options"] for k, v in answers.items()),
            "unapproved method")


def link(order, hints, answers):
    """Backward closure confined to declared choices. Leaves gaps for diagnosis.
    This is a relaxed model. Actual availability and goals are checked elsewhere.
    """
    validate(hints, answers)
    preferences = {}
    for k, q in hints["questions"].items():
        preferences[q["slot"], q["target"]] = answers[k]
    actions = {a["id"]: a for a in order["actions"]}
    result, trace = {}, []
    common = set(order["initial"])
    for slot, goals, avoid, signal in phases(order):
        base = common.union(signal)
        chosen, seen = [], set()
        providers = hints["sources"][slot]

        def include(target):
            if target in seen or target in base:
                return
            seen.add(target)
            options = providers.get(target, [])
            pick = preferences.get((slot, target))
            cause = "nomination" if pick else "unique"
            if not pick and len(options) == 1:
                pick = options[0]
            if not pick:
                trace.append(dict(slot=slot, target=target, source="unresolved"))
                return
            trace.append(dict(slot=slot, target=target, source=cause, action=pick,
                              alternatives=len(options)))
            if pick in chosen:
                return
            chosen.append(pick)
            for needed in actions[pick]["needs"]:
                include(needed)

        for target in goals:
            include(target)
        while True:
            count = len(chosen)
            generated = base.union(*(actions[name]["adds"] for name in chosen))
            for fact in avoid:
                if fact in generated:
                    include("-"+fact)
            if count == len(chosen):
                break
        result[slot] = chosen
        if slot == p.PREP:
            common = generated.difference(*(actions[name]["drops"] for name in chosen))
    return dict(proposed=result, trace=trace)


def check(hints, answers, record):
    """L3 authorizes only nominations or explicit, unambiguous support links."""
    validate(hints, answers)
    permits = {(q["slot"], q["target"]): answers[k] for k, q in hints["questions"].items()}
    supported = {slot: [] for slot in hints["menus"]}
    for item in record["trace"]:
        if item["source"] == "unresolved":
            continue
        slot, target, pick = item["slot"], item["target"], item["action"]
        options = hints["sources"][slot][target]
        require((item["source"] == "nomination" and permits.get((slot, target)) == pick)
                or (item["source"] == "unique" and options == [pick]), "unsupported choice")
        if pick not in supported[slot]:
            supported[slot].append(pick)
    require(supported == record["proposed"], "missing support links")
    return supported


DEVICES = (Device("means-board/1", BOARD, frozenset({"L3"}), board),
           Device("support-links/1", LINK, frozenset({"L3"}), link))
