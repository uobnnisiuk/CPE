"""Inspect only statically eligible new versions of historical whole drafts."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,version
from cpe.studio import binding,branching,instruments,pool,salvage
from cpe.studio.work import content
from study_access264 import histories


def screen(o,text):
    report = instruments.incident(o,text)
    trace = branching.trace(o,report)
    return dict(text=text,screen=report,trace=trace,units=branching.files(text,trace["calls"]))


def study(private=None):
    rows,observations,exams = {},{},{}
    for label,o,ds,calls in histories():
        era,mode,key = label.split("-")
        for d in ds:
            proposal = binding.expose(o,d)
            if not proposal:
                continue
            edit,body = proposal
            text = content(body,o)
            ref = label+"-"+str(d["number"])
            pin = version([o,text])
            if pin not in observations:
                observations[pin] = screen(o,text)
            new = observations[pin]
            if not private:
                rows[ref] = dict(edit=edit,source=version(d["text"]),product=version(text),
                                 slot=d["calls"],later=len(calls)-d["calls"],
                                 observed=salvage.observed(new),passed=new["trace"]["passed"],
                                 ready=sorted(pool.complete(new)),screen=new["screen"])
                continue
            from studio_evidence import snapshot
            from study_movement153 import outcomes
            if era not in exams:
                pins = decode(read(Path("records",era,"results.json")))["criteria"]
                exams[era] = snapshot(private/era/"exam",pins)
            if "score" not in new:
                tests = decode(exams[era][key+".exam.json"])
                hits = outcomes(o,text,tests) if salvage.observed(new) else None
                index = 1
                result = {}
                for a in o["api"]:
                    name = a["name"]
                    stop = index+len(tests[name])
                    result[name] = len(hits & set(range(index,stop))) if hits is not None else None
                    index = stop
                new["score"] = result
            rows[ref] = new["score"]
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if sys.argv[1:] else None)))
