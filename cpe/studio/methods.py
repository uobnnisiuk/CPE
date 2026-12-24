"""IMP exports closed observations. Only the installed L3 policy can act on them."""
from collections import defaultdict

from ..plant import decode, digest, require, version

SLOT = "studio/methods.json"
APPROVED = "ade7eb929e4934a2ad0953d3a1cebec9e4da9a66762d008fce358d928433e74e"
SCHEMA = "studio.methods/2"


def install(pins, model, limits):
    data = pins.raw[SLOT]
    require(digest(data) == APPROVED, "unapproved experience")
    bank = decode(data)
    require(bank["schema"] == SCHEMA and bank["equipment"] == version([model, limits]),
            "experience out of scope")
    return bank


def features(order, phase, history):
    # Observe only the prefix before the first draft, even on historical runs.
    initial = []
    for event in history:
        if event["operation"] == "draft":
            break
        if event["operation"] != "note":
            initial.append(event)
    signal = "direct"
    if initial:
        first = initial[0]
        result = first["observation"]
        signal = first["operation"]
        if isinstance(result, dict):
            state = result.get("scope", result.get("status"))
            if (state in ("unavailable", "uncontrolled") or signal == "experiment"
                    or (signal == "test" and not state.startswith(("observed", "prediction ", "single input")))):
                signal = "weak probe"
            elif signal in ("read", "search"):
                signal = "lookup"
    return dict(phase=phase, signal=signal, executable="examples" in order,
                distributed=len(order["files"]) >= 3)


def recall(bank, order, query):
    if bank is None:
        return None
    # Nearest stratum. Votes are per distinct order per treatment. Do not let
    # repeated runs on a development task masquerade as transfer.
    eligible = []
    here = version(order)
    for case in bank["cases"]:
        state = case["state"]
        if case["input"] == here or state["phase"] != query["phase"]:
            continue
        if state["executable"] != query["executable"]:
            continue
        distance = 2*(query["signal"] != state["signal"]) + (query["distributed"] != state["distributed"])
        if distance <= 1 or query["phase"] != "create":
            eligible.append((distance, case))
    nearest = min((n for n,_ in eligible), default=None)
    vote = defaultdict(lambda: defaultdict(list))
    refs = []
    for distance, case in eligible:
        if distance == nearest:
            vote[case["method"]][case["input"]].append(case)
            refs.append(version(case))
    scores = {}
    for method, group in sorted(vote.items()):
        # Conservative under mixed outcomes, retrospective concerns and regressions.
        scores[method] = dict(orders=len(group),
            supported=sum(all(row["accepted"] and not row["caution"] and not row["regressed"] for row in rows)
                          for rows in group.values()),
            failed=sum(any(not row["accepted"] for row in rows) for rows in group.values()),
            cautions=sum(any(row["caution"] for row in rows) for rows in group.values()),
            regressions=sum(any(row["regressed"] for row in rows) for rows in group.values()))
    return dict(source=APPROVED, distance=nearest, cases=refs, scores=scores)
