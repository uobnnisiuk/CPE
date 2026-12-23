"""Compare ordinary and probe-diverse planning hypotheses on the same one-question budget."""
from pathlib import Path

from audit_e22 import REF as BASE, arguments, audit_experiment, audit_groups
import grade_e22
import grade_e23

REF = "ef5ee7323bcd2d89939a037a87b64e9e90763065"
DEST = Path(__file__).resolve().parent/"records/e23"


def decision(groups):
    base, trial = (groups[k]["total"] for k in ("active", "diverse"))
    gain = trial["accepted"] > base["accepted"]
    conditional = (not (trial["escapes"] or trial["inconclusive"] or trial["over_budget"])
                   and trial["accepted"] >= max(2, base["accepted"])
                   and trial["good_per_hour"] >= 0.90*base["good_per_hour"]
                   and (gain or trial["escapes"] < base["escapes"]))
    before, after = (groups[k]["runs"] for k in ("active", "diverse"))
    changed = [k for k in before if before[k]["query"]["index"] != after[k]["query"]["index"]]
    routing = [k for k in before if before[k]["harness"] != after[k]["harness"]]
    return dict(conditional=conditional, improved=conditional and gain,
                changed_question=changed, changed_harness=routing,
                vector_width=dict(active=4, diverse=36, final=5))


def check(held, write, prior_held=None):
    print("E22 orders for mechanism checks only")
    old = audit_groups(DEST/"exploration", grade_e22, dict(diverse=REF), prior_held)["diverse"]
    print("E23 held-out comparison")
    audit_experiment(DEST, grade_e23, dict(active=BASE, diverse=REF), decision, held, write,
                     exploration=dict(old, grading=grade_e22.PINS))


if __name__ == "__main__":
    check(**arguments(__doc__, prior=True))
