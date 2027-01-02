"""Post-diagnostic check of the existing recovery on each rejected paired proposal."""
import sys
from pathlib import Path
from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching,instruments,salvage
from cpe.studio.work import content
from cross_activity269 import ROOT,score


def check(exam=None):
    raw = decode(read(ROOT/"activity.json"))
    order = decode(read(Path("examples/e269/q1.json")))
    results = {}
    for key in ("q1a","q1b"):
        item = raw[key]["trial"]
        initial = dict(text=item["product"],screen=item["public"])
        require(initial["screen"]==dict(verdict="Fail",checked=0,errors=["ValueError function reference"]),
                "different refusal")
        proposal = salvage.alternative(order,initial,True)
        if proposal:
            edit,text = proposal
            body = content(text,order)
            require(initial["text"]!=body,"original must not run")
            report = instruments.incident(order,body)
            results[key] = dict(source=version(initial),edit=edit,trial=dict(product=body,public=report),
                                passed=branching.trace(order,report)["passed"])
    if exam:
        require(encode(results)==read(ROOT/"recovered.json"),"unsealed recovery")
        return score(results,exam)
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(check(Path(sys.argv[1]) if sys.argv[1:] else None)))
