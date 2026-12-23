"""Bounded L3 design space: concurrent-capable producers and one fan-in."""
import json
from ..plant import require


def proposal(request, brief, outputs, issue):
    choices = list("ABC"[:len(outputs)-1])
    assignment = dict(type="string", enum=choices)
    schema = dict(type="object", required=["owners", "gate"], additionalProperties=False,
                  properties=dict(owners=dict(type="object", required=list(outputs),
                      additionalProperties=False, properties={k: assignment for k in outputs}),
                      gate=dict(type="string", enum=["inspect"])))
    text = ("Design independent work packages for a report. Assign each field to one team. "
            "Group related fields that share calculations. Use at least TWO distinct teams "
            "from " + ", ".join(choices) + ". Keep related fields together. Each team reads "
            "the original input. All results merge for final inspection. JSON only.\n"
            + request + "\n" + json.dumps(brief, ensure_ascii=False))
    if issue:
        text += "\nFix rejected allocation: " + issue
    return dict(format="json", text=text, schema=schema)


def groups(plan, outputs):
    require(type(plan) is dict and set(plan) == {"owners", "gate"} and plan["gate"] == "inspect",
            "missing gate or unauthorized operation")
    owners = plan["owners"]
    require(type(owners) is dict and owners.keys() == set(outputs), "one owner per field")
    choices = list("ABC"[:len(outputs)-1])
    require(all(label in choices for label in owners.values()), "unknown producer")
    active = sorted(set(owners.values()))
    require(2 <= len(active) <= min(3, len(outputs)-1),
            "Use different teams for distinct work. Both A and B can be used.")
    return [[key for key in outputs if owners[key] == label] for label in active]
