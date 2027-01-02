"""Measure delivery separately from planning and initial tool argument acceptance."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from study_outcome import receipts
from study_review282 import summarize
from study_review284 import transfer


def initial(calls):
    c = calls[0]
    return version({k:c[k] for k in ("node","seed","maximum","device","message","response")})


def compare(era):
    require(era in ("e285","e286"), "experiment")
    src, root = Path("examples")/era, Path("records")/era
    setup, report = {}, {}
    data = decode(read(root/"results.json"))
    require(decode(read(src/"manifest.json")) == decode(read(Path("examples/e285/manifest.json"))),
            "order change")
    for key, sub in (("q2",""), ("q1","transfer")):
        reference = Path("examples/e284")/sub
        require(read(src/(key+".json")) == read(reference/(key+".json")) and
                data["criteria"][key+".exam.md"] == decode(read(reference/"criteria.json"))[key+".exam.md"],
                "different G1 or criteria")
        order, _, calls = receipts(root,"measures",key)
        if key=="q1":
            require(transfer(order["request"])==order, "duration drift")
        row = data["arms"]["measures"][key]
        info = summarize(root,"measures",key,row,setup)
        require(calls and calls[0]["node"]=="program", "changed first task")
        info.update(first=initial(calls))
        if era=="e286":
            prev = receipts(Path("records/e285"),"measures",key)[2]
            info.update(same_first=initial(prev)==initial(calls),
                        correction=len(calls)>1 and calls[1]["node"]=="program" and
                        "Tool refused" in calls[1]["message"]["text"])
        report[key] = info
    require(setup["conditions"]==decode(read(Path("records/e282/comparison.json")))["conditions"],
            "different station or limits")
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare(sys.argv[1])))
