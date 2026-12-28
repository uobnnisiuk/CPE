"""After sealing, split the first measured repair by interface. No installation."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio.interventions import transfer
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts
from study_witness190 import trace


def compare(exam):
    root = Path("records/e190")
    released = decode(read(root/"results.json"))
    bank = snapshot(exam,released["criteria"])
    rows = {}
    for mode,entries in released["arms"].items():
        for key in entries:
            order,data,calls = receipts(root,mode,key)
            for step in trace(order,data,calls) or []:
                if not step["observed"] or "proposed" not in step:
                    continue
                base,other = [data["attempts"][step[k]-1] for k in ("draft","proposed")]
                public = {a["name"]:a["tests"] for a in order["api"]}
                require(len(public)==2 and base["units"] and other["units"],"pair not available")
                cases = decode(bank[key+".exam.json"])
                versions = dict(base=base["text"],proposal=other["text"])
                versions.update({k:transfer(order,base,other,[k]) for k in public})
                prior = outcomes(order,base["text"],cases)
                require(prior is not None,"unobserved baseline")
                test = {}
                for name,text in versions.items():
                    shown = outcomes(order,text,public)
                    hidden = outcomes(order,text,cases)
                    result = dict(source=version(text),public=None if shown is None else sorted(shown))
                    if hidden is not None:
                        result.update(passed=len(hidden),gained=len(hidden-prior),
                                      kept=len(hidden&prior),lost=len(prior-hidden))
                    test[name] = result
                rows[mode+"-"+key] = test
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare(Path(sys.argv[1]))))
