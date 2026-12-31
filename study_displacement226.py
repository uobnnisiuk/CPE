"""After sealing, pair actual inference opportunities by seed, never by best draft.

Deltas are treatment minus control. Request identity covers message, seed and
generation limit. Text identity is only the model reply. The product at a slot
is the last retained version through that call, including deterministic work.
Missing calls and unobserved outcomes are null. No counterfactual is scored.
"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from study_outcome import receipts


def arm(root, mode, row, movement):
    order, book, calls = receipts(root, mode, "q1")
    steps, scores = row["trials"], movement["trials"]
    drafts = book["attempts"] if book else []
    states = {}
    for i, (draft, trial, score) in enumerate(zip(drafts, steps, scores, strict=True), 1):
        selected = draft["selected"]
        require(draft["number"] == trial["step"] == score["draft"] == i and
                selected == trial["selected"] == score["selected"] and
                draft["base"] == trial["base"] == score["base"] and
                draft["calls"] == trial["calls"] and 1 <= draft["calls"] <= len(calls)
                and trial["public_ids"] == draft["trace"]["passed"], "draft drift")
        states[draft["calls"]] = selected

    slots, retained = [], None
    for i, (c, meter) in enumerate(zip(calls, row["calls"], strict=True), 1):
        seed = c["seed"]
        require(seed == row["seed"]+i-1 == meter["seed"] and c["node"] == meter["node"],
                "call drift")
        retained = states.get(i, retained)
        trial = steps[retained-1] if retained else None
        public = None if not trial or trial["unobserved"] else len(trial["public_ids"])
        reply = c.get("response", {}).get("text")
        slots.append(dict(seed=seed, node=c["node"], maximum=c.get("maximum"),
                          message=version(c["message"]), reply=version(reply) if reply is not None else None,
                          public=public, independent=scores[retained-1]["passed"] if retained else None,
                          selected=retained, product=version(drafts[retained-1]["text"]) if retained else None))
    require(retained == row["selected"], "retained draft drift")
    last = slots[-1] if slots else {}
    return version(order), dict(slots=slots, seed=row["seed"],
                                resources=row["resources"], exam_ns=row["exam_ns"],
                                retained=retained, public=last.get("public"), independent=last.get("independent"),
                                delivered=row["delivered"])


def pair(control, treatment):
    require(control["seed"] == treatment["seed"], "seed mismatch")
    left, right = control["slots"], treatment["slots"]
    compared = []
    for i in range(max(len(left), len(right))):
        def same(key):
            if i >= min(len(left), len(right)) or left[i][key] is None or right[i][key] is None:
                return None
            return left[i][key] == right[i][key]

        request = same("message") and same("maximum")
        answer = same("reply")
        compared.append(dict(seed=control["seed"]+i,
                             control=left[i]["node"] if i<len(left) else None,
                             treatment=right[i]["node"] if i<len(right) else None,
                             same_request=request, same_reply=answer, same_retained=same("product")))

    def prefix(*keys):
        return next((i for i, r in enumerate(compared) if not all(r[k] for k in keys)), len(compared))

    def delta(key):
        if control[key] is not None and treatment[key] is not None:
            return treatment[key] - control[key]

    costs = {key:treatment["resources"][key]-value for key,value in control["resources"].items()}
    return dict(request_prefix=prefix("same_request"), reply_prefix=prefix("same_reply"),
                common_prefix=prefix("same_request", "same_reply"), by_seed=compared,
                public_delta=delta("public"), independent_delta=delta("independent"),
                delivery_delta=delta("delivered"), resource_delta=costs, exam_ns_delta=delta("exam_ns"))


def report(root):
    capacity = decode(read(root/"capacity.json"))
    movement = decode(read(root/"movement.json"))
    styles = ("baseunit", "basealone", "baseallocate")
    expected = {s+b for s in styles for b in "ab"}
    require(capacity["arms"].keys() == movement.keys() == expected, "arm coverage")
    arms, pairs, orders, counts = {}, {}, set(), set()
    for mode, row in capacity["arms"].items():
        require(movement[mode].keys() == {"q1"}, "order coverage")
        score = movement[mode]["q1"]
        counts.add(score["cases"])
        pin, arms[mode] = arm(root, mode, row, score)
        orders.add(pin)
    require(len(orders) == len(counts) == 1, "unmatched order or battery")
    for b in "ab":
        target = "baseallocate"+b
        pairs[target] = {s+b:pair(arms[s+b], arms[target]) for s in styles[:2]}
    return dict(public_cases=capacity["public_cases"], independent_cases=counts.pop(),
                arms=arms, pairs=pairs)


if __name__ == "__main__":
    path, = sys.argv[1:]
    sys.stdout.buffer.write(encode(report(Path(path))))
