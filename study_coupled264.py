"""First observable change of two ends of a failing edge. Known material only."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read
from cpe.studio.interventions import coupled
from cross_pair264 import public,results
from study_access264 import histories


def study(private=None):
    rows = {}
    for label,o,ds,calls in histories():
        for i in range(2,len(ds)+1):
            match = coupled(o,ds[:i])
            if not match:
                continue
            plan,(left,right) = match
            ds4 = dict(base=ds[plan["first"]-1]["text"],A=left,B=right,AB=ds[i-1]["text"])
            if private:
                from studio_evidence import snapshot
                from study_movement153 import outcomes
                era,_,key = label.split("-")
                pins = decode(read(Path("records",era,"results.json")))["criteria"]
                tests = decode(snapshot(private/era/"exam",pins)[key+".exam.json"])
                rows[label] = results({k:outcomes(o,v,tests) for k,v in ds4.items()})
            else:
                rows[label] = dict(plan=plan,**public(o,ds4))
            break
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if sys.argv[1:] else None)))
