"""Finite differential trial of the production inspector. No planner, model or live orders."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from grade_playbook import evaluate, pin
from cpe.playbook.inspector import inspect


def worlds():
    # Each entry includes the independently counted number of valid policies.
    # A temporary forbidden fact must be removed after the signal.
    yield "handoff", dict(
        contract="playbook/1", request="Prepare before deciding where to send the file.",
        initial=["file"], handoff=["ready"], budget=3,
        actions=[
            dict(id="stage", needs=["file"], adds=["ready", "pending"], drops=["file"], cost=1),
            dict(id="send", needs=["ready", "online", "pending"], adds=["sent"], drops=["pending"], cost=2),
            dict(id="keep", needs=["ready", "offline", "pending"], adds=["stored"], drops=["pending"], cost=2)],
        cases=[
            dict(id="live", signal=["online"], goal=["sent"], avoid=["pending"]),
            dict(id="delay", signal=["offline"], goal=["stored"], avoid=["pending"])]), 1

    # Both paths may use the same action. A third path may be empty.
    # Four ways with no preparation, one way with shared logging.
    yield "shared_signal", dict(
        contract="playbook/1", request="Record approval and send only when requested.",
        initial=["ready"], handoff=["ready"], budget=3,
        actions=[
            dict(id="log", needs=["ready"], adds=["logged"], drops=[], cost=1),
            dict(id="send", needs=["consent"], adds=["sent"], drops=[], cost=2)],
        cases=[
            dict(id="note", signal=["consent"], goal=["logged"], avoid=["sent"]),
            dict(id="publish", signal=["consent"], goal=["sent", "logged"], avoid=[]),
            dict(id="hold", signal=[], goal=["ready"], avoid=["sent"])]), 5

    # Only the second path consumes the handoff fact. A tighter budget makes it impossible.
    choice = dict(
        contract="playbook/1", request="Decide the fate of a request at handoff.",
        initial=["armed", "key"], handoff=["armed"], budget=2,
        actions=[
            dict(id="store", needs=["key"], adds=["stored"], drops=["key"], cost=1),
            dict(id="publish", needs=["key", "armed"], adds=["released"], drops=["armed"], cost=2)],
        cases=[
            dict(id="local", signal=[], goal=["stored"], avoid=["key"]),
            dict(id="transfer", signal=[], goal=["released"], avoid=["armed"])])
    yield "consume", choice, 1
    yield "infeasible", dict(choice, budget=1), 0


def policies(order):
    """Every word up to the action count, including repeats, independently for each part."""
    ids = [a["id"] for a in order["actions"]]
    cases = [c["id"] for c in order["cases"]]
    words = [word for n in range(len(ids)+1) for word in product(ids, repeat=n)]
    sha = pin(order)
    for prep, *parts in product(words, repeat=1+len(cases)):
        yield dict(contract="policy/1", order=sha, prep=list(prep),
                   branches={k: list(w) for k, w in zip(cases, parts, strict=True)})


def mutations():
    _, order, _ = next(worlds())
    ref = dict(contract="policy/1", order=pin(order), prep=["stage"],
               branches={"live": ["send"], "delay": ["keep"]})
    if not evaluate(order, ref):
        raise ValueError("invalid control")
    for name, patch in (
        ("contract", dict(contract="policy/2")), ("stale", dict(order="0"*64)),
        ("extra", dict(score=True)), ("unknown", dict(prep=["invent"])),
        ("not_list", dict(prep="stage")), ("wrong_type", dict(prep=[True])),
        ("late", dict(prep=[])), ("repeat", dict(prep=["stage", "stage"])),
        ("early", dict(prep=["stage", "send"])), ("missing", dict(branches={"live": ["send"]})),
        ("extra_case", dict(branches=dict(ref["branches"], other=[]))),
        ("blind", dict(branches=dict(ref["branches"], live=["keep"]))),
        ("empty", dict(branches=dict(ref["branches"], delay=[]))),
        ("cross_repeat", dict(branches=dict(ref["branches"], live=["stage", "send"]))),
    ):
        yield name, order, dict(ref, **patch)
    # Rebind the product so that rejection must follow from the changed requirements.
    first, second = order["cases"]
    for name, patch in (
        ("budget", dict(budget=2)), ("invalid_budget", dict(budget=True)),
        ("avoid", dict(cases=[dict(first, avoid=["sent"]), second])),
        ("signal", dict(cases=[dict(first, signal=["online", "file"]), second])),
        ("handoff", dict(handoff=["ready", "file"])),
        ("missing_fact", dict(initial=["other"])),
    ):
        changed = dict(order, **patch)
        yield name, changed, dict(ref, order=pin(changed))


def challenge():
    counts, issues = {}, Counter()

    def compare(order, candidate):
        expected = evaluate(order, candidate)
        result = inspect(order, candidate)
        passed = result["verdict"] == "Pass"
        if passed != expected:
            issues["false_accepts" if passed else "false_rejects"] += 1
        if (result["verdict"] not in ("Pass", "Fail") or bool(result["errors"]) == passed
                or result["checked"] not in (0, len(order["cases"]))
                or (passed and result["checked"] != len(order["cases"]))):
            issues["invalid_reports"] += 1
        return expected

    for name, order, expected_count in worlds():
        totals = Counter(compare(order, policy) for policy in policies(order))
        if totals[True] != expected_count:
            issues["reference_count"] += 1
        counts[name] = dict(tested=totals.total(), accepted=totals[True], rejected=totals[False])
    rejected = []
    for name, order, invalid in mutations():
        if compare(order, invalid):
            issues["invalid_mutant_control"] += 1
        else:
            rejected.append(name)
    exhaustive = {k: sum(c[k] for c in counts.values()) for k in ("tested", "accepted", "rejected")}
    return dict(worlds=counts, exhaustive=exhaustive, mutation_controls=rejected, errors=dict(issues))


if __name__ == "__main__":
    result = challenge()
    print(json.dumps(result, sort_keys=True, indent=2))
    sys.exit(1 if result["errors"] else 0)
