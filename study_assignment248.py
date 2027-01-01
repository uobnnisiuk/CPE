"""Post-selection paired audit. Do not resume a changed order on a stale answer."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio.comparison import BRIEFING
from study_routes240 import record


def study():
    trials = decode(read(Path("records/e248/trials.json")))
    require(trials["selected"]==BRIEFING,"not the frozen candidate")
    result = {}
    for group in ("search","select"):
        for key,r in trials[group]["rows"].items():
            era,q,mode = key.split("-")
            prefix = record(Path("records")/era,q,mode[-1],"briefing",controls=("reclaim",))
            entry = r["items"][BRIEFING]
            require(prefix["slot"]==r["slot"] and prefix["missing"]==entry["message"],
                    "different processing step")
            msg, = [e["details"]["message"] for e in entry["record"]["events"]
                    if e["event"]=="Inference"]
            require(version(msg)==prefix["missing"],"lost prompt")
            result[key] = dict(prefix=prefix,target=r["target"],base=r["base"],
                               matched_experiment=r["scores"][BRIEFING],
                               before=r["scores"]["plain"],
                               inputs=dict(plain=r["plain_input"],**{l:e["record"]["input"]
                                           for l,e in r["items"].items()}))
            if group=="search":
                counts = result[key]["inputs"]
                require(counts["repeat"]==counts["front"]==counts["pad"] and
                        counts["order"]==counts["plain"],"unmatched input lengths")
    controls = {era+"-"+q+"-"+b:record(Path("records")/era,q,b,"briefing",controls=("reclaim",))
                for era,q in (("e234","q1"),("e245","q2")) for b in "ab"}
    return dict(placement=BRIEFING,local=result,prior=controls)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
