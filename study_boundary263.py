"""Assisted diagnosis on sealed historical texts only. No production import of this module."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import instruments, branching
from study_outcome import receipts
from cross_after263 import ROOT, score


def study():
    results = {}
    for b in "ab":
        o,m,_ = receipts(ROOT,"basealone"+b,"q1")
        def record(label,d,text):
            verdict = instruments.incident(o,text)
            results[label] = dict(origin=version(d["text"]),number=d["number"],
                passed=branching.trace(o,verdict)["passed"],trial=dict(product=text,public=verdict))
        d = next(x for x in m["attempts"] if x["screen"]["errors"]==["ValueError forbidden Delete"])
        # Both dictionaries are fresh locals. Every deletion is guarded by membership.
        old = "del current_opening[printer]"
        require(d["text"].count(old)==2 and d["text"].count("current_opening = {}")==2,
                "source drift")
        safe = d["text"].replace(old,"current_opening.pop(printer)")
        record(b+"-interface",d,safe)
        event = "t" if b=="a" else "hour"
        changed = safe.replace("for "+event+" in xs:","for pos, "+event+" in enumerate(xs):",1)
        changed = changed.replace("current_opening[printer] = "+("None" if b=="a" else "hour"),
                                  "current_opening[printer] = pos",1)
        changed = changed.replace("elapsed_hours = t -","elapsed_hours = pos -",1) if b=="a" else (
                  changed.replace("closing_time = hour","closing_time = pos",1))
        require(changed.split("def handover")[1]==safe.split("def handover")[1],"sibling drift")
        record(b+"-clock",d,changed)

    o,m,_ = receipts(ROOT,"basealonea","q1")
    d = m["attempts"][-1]
    before = d["text"]
    require(before.count("for i, event in enumerate(xs):")==2 and
            "times.append(i - printer_state[printer])" in before,"different subject")
    # Use the original calculation. Change the origin on both sides of subtraction.
    start = before.index("    result = []")
    end = before.index("def handover")
    use = before[:start]+"    return times\n\n"+before[end:]
    def shift(text):
        return text.replace("enumerate(xs):","enumerate(xs, 1):")
    record("report",d,use)
    record("origin",d,shift(before))
    record("both",d,shift(use))
    # No lambda/key function is admitted. Use the available tuple ordering operation.
    rank = shift(use).replace("result.append(i + 1)","result.append((printer_state[i], i + 1))").replace(
           "    return result","    return [pair[1] for pair in sorted(result)]")
    record("handover",d,rank)
    return results


if __name__=="__main__":
    rows = study()
    sys.stdout.buffer.write(encode(score(rows,Path(sys.argv[1])) if sys.argv[1:] else rows))
