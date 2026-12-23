"""L1. Compare observed checks, never infer a pass for a missing result."""
from ..plant import require, version


def change(before, after):
    old = before["checks"] if before else {}
    new = after["checks"]

    def both(a, b):
        return sorted(k for k in old.keys() & new.keys() if old[k] == a and new[k] == b)

    resolved, added = both("Fail", "Pass"), both("Pass", "Fail")
    lost = sorted(old.keys() - new.keys())
    return dict(resolved=resolved, remaining=both("Fail", "Fail"), introduced=added,
                retained=both("Pass", "Pass"), unobserved=lost,
                newly_observed=sorted(new.keys() - old.keys()),
                progress=bool(resolved and not added and not lost))


def decide(observation, prior, attempt, maximum, parents, *, retain=()):
    """Choose an authorized work instruction. No authority to release or rewrite a parent."""
    delta = change(prior, observation)
    failures = observation["failures"]
    if any(item["scope"] == "parent" for item in failures):
        action = "refer-parent"
    elif not failures:
        action = "checked"
    elif attempt >= maximum:
        action = "limit"
    elif prior and not delta["progress"]:
        action = "stalled"
    else:
        action = failures[0]["strategy"]
        if action in retain and not prior:
            action = "revise"
    return dict(action=action, target=observation["target"], parent_refs=parents,
                observed=version(observation), prior=version(prior) if prior else None,
                delta=delta, attempt=attempt, remaining=maximum-attempt)


def command(observation, decision, code, prefix):
    require(decision["observed"] == version(observation) and
            observation["target"] == version(code), "stale observation")
    return dict(node=observation["node"], previous=version(code), reuse=version(prefix),
                defects=[f["id"] for f in observation["failures"]],
                strategy=decision["action"], decision=version(decision), hint="withdrawn")
