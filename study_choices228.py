"""Post-seal only. Compare calls at equal seeds and products at actual retention.

The public view uses published meters and grades. With a sealed battery, repeat
all measurements and emit aggregate counts only. A proposal is compared with
its live parent, while novelty uses *all* earlier drafts in that arm. Matching
a previously observed gain does not establish that its implementation moved.
"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from study_displacement226 import arm, pair
from study_outcome import receipts


def history(trials, measurements, n):
    """(passed, unobserved) sets are transient. Never infer failure from missing data."""
    def counts(result):
        hit, missing = result
        return dict(passed=len(hit) if len(missing)<n else None, unobserved=len(missing))

    def delta(before, after):
        old, absent = before
        hit, missing = after
        overlap = n-len(absent|missing)
        if overlap:
            return dict(compared=overlap, gained=len(hit-old-absent),
                        lost=len(old-hit-missing), kept=len(old & hit))

    seen, retained, gaps = set(), set(), set()
    rows, selected = [], None
    for i, (trial, result) in enumerate(zip(trials, measurements, strict=True), 1):
        require(trial["base"]==selected and trial["selected"] in (i, selected)
                and trial["selected"] is not None, "retention drift")
        selected = trial["selected"]
        active = measurements[selected-1]
        hit, missing = result
        row = dict(step=i, base=trial["base"], selected=selected,
                   proposal=counts(result), retained=counts(active))
        if i>1:
            base = measurements[trial["base"]-1]
            fresh = hit-seen
            row.update(proposal_delta=delta(base,result), retained_delta=delta(base,active),
                       prior_union=len(seen), prior_gaps=len(gaps-seen),
                       new_over_observed=len(fresh) if len(missing)<n else None,
                       confirmed_new=len(fresh-gaps) if len(missing)<n else None,
                       only_seen_on_rejected=len((hit & seen)-retained) if len(missing)<n else None)
        rows.append(row)
        seen.update(hit)
        gaps.update(missing)
        retained.update(active[0])
    if not rows:
        return None
    return dict(first=rows[0]["proposal"], final=counts(active),
                final_delta=delta(measurements[0],active), trials=rows,
                observed_union=len(seen), union_uncertain=len(gaps-seen),
                observed_retained_union=len(retained), only_on_rejected=len(seen-retained),
                lost_by_final=len(seen-active[0]-active[1]))


def rescore(order, drafts, cases, scores):
    from study_movement153 import outcomes
    n = sum(map(len,cases.values()))
    require(n == scores["cases"], "battery size")
    measurements = []
    for draft in drafts:
        hit = outcomes(order,draft["text"],cases)
        measurements.append((hit,set()) if hit is not None else (set(),set(range(1,n+1))))
    result = history(drafts, measurements, n)
    for row, prior in zip((result or {}).get("trials",[]), scores["trials"], strict=True):
        change = row.get("proposal_delta")
        expected = dict(draft=row["step"], base=row["base"], selected=row["selected"],
                        passed=row["proposal"]["passed"])
        if change:
            expected.update({k:change[k] for k in ("gained","lost","kept")})
        require(prior==expected, "independent movements changed")
    return result


def profile(root, mode, row, scores, drafts, calls):
    _, summary = arm(root,mode,row,scores)
    points = []
    for draft, trial in zip(drafts,row["trials"],strict=True):
        tests = draft["trace"]["conditions"]
        require(len(tests)==trial["public_cases"], "public coverage")
        points.append((set(draft["trace"]["passed"]),
                       {t["id"] for t in tests if t["result"]=="unobserved"}))
    summary["progress"] = history(drafts,points,row["trials"][0]["public_cases"]) if drafts else None
    for i, (slot,c,meter) in enumerate(zip(summary["slots"],calls,row["calls"],strict=True),1):
        head = c["message"].get("start","")
        target = head[4:-6] if head.startswith("def ") and head.endswith("(xs):\n") else None
        slot.update(requested=target or ("all" if c["node"] in ("draft","retry") else None),
                    input=meter["input"],output=meter["output"], elapsed_ns=c["elapsed_ns"],
                    proposals=[dict(step=d["number"], **d["plan"]) for d in drafts if d["calls"]==i])
    return summary


def compare(control, treatment):
    result = pair(control,treatment)
    for slot, left, right in zip(result["by_seed"],control["slots"],treatment["slots"]):
        slot.update(control_target=left["requested"], treatment_target=right["requested"])
        for key in ("input","output","elapsed_ns"):
            slot[key+"_delta"] = right[key]-left[key] if None not in (left[key],right[key]) else None
    return result


def report(root, exam=None):
    capacity = decode(read(root/"capacity.json"))
    movement = decode(read(root/"movement.json"))
    controls = ("baseunit","basealone","baseredirect")
    expected = {s+b for s in (*controls,"baseevidence") for b in "ab"}
    require(capacity["arms"].keys()==movement.keys()==expected, "arm coverage")
    if exam:
        from studio_evidence import snapshot
        pins = decode(read(root/"results.json"))["criteria"]
        cases = decode(snapshot(exam,pins)["q1.exam.json"])
    arms, pairs, inputs, totals = {}, {}, set(), set()
    for mode,row in capacity["arms"].items():
        require(movement[mode].keys()=={"q1"}, "order coverage")
        order,book,calls = receipts(root,mode,"q1")
        drafts = book["attempts"] if book else []
        scores = movement[mode]["q1"]
        totals.add(scores["cases"])
        inputs.add(version(order))
        if exam:
            arms[mode] = rescore(order,drafts,cases,scores)
        else:
            arms[mode] = profile(root,mode,row,scores,drafts,calls)
    require(len(inputs)==len(totals)==1, "unmatched jobs")
    result = dict(arms=arms, independent_cases=totals.pop())
    if not exam:
        for b in "ab":
            for name,other in (("baseevidence",controls),("baseredirect",("baseunit",))):
                pairs[name+b] = {s+b:compare(arms[s+b],arms[name+b]) for s in other}
        result.update(pairs=pairs,public_cases=capacity["public_cases"])
    return result


if __name__=="__main__":
    root,*paths = map(Path,sys.argv[1:])
    sys.stdout.buffer.write(encode(report(root,*paths)))
