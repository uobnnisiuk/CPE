"""Researcher interventions on E199 failures only. No connection to studio production."""
from pathlib import Path
from itertools import product
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import bindings, branching, instruments
from study_movement153 import outcomes
from studio_evidence import snapshot


def variants(name,models):
    model = models[name]
    if name.startswith("e193-"):
        # Intervals are half-open. Keep the original choice of storage and the two
        # observed finish routines, both of which consume an integer indicator list.
        updates = """if x == 3:
    active_requests = []
elif x == 1:
    active_requests.append(i + 3)
elif x == 2:
    active_requests.append(i + 5)
active = int(bool(active_requests) and max(active_requests) > i)
"""
        if "recorded[i] = 0" in model["event"]:
            updates += "recorded[i] = active"
        else:
            require("recorded.append(0)" in model["event"],"unknown state layout")
            updates += "recorded.append(active)"
        for fix,finish in product((False,True),("e193-71","e193-83")):
            yield dict(update=fix,finish=finish),dict(model,event=updates if fix else model["event"],
                                                    finish=models[finish]["finish"])
    else:
        require(name in ("e196-71","e196-83"),"outside panel cohort")
        event = model["event"]
        require(event.count("current_time + 2")==1 and event.count("pass")==2,"changed panel")
        for timing,blank in product((False,True),repeat=2):
            revised = event.replace("current_time + 2","current_time + 3") if timing else event
            if blank:
                revised = revised.replace("pass","result_1.append(0)")
            yield dict(timing=timing,blank=blank),dict(model,event=revised)


def study(private):
    fixed = decode(read(Path("records/e199/fixed.json")))
    models = {k:v["model"] for k,v in fixed.items()}
    require(models.keys()=={era+"-"+s for era in ("e193","e196") for s in ("71","83")},"coverage")
    result = {}
    for name in models:
        era = name.split("-")[0]
        order = decode(read(Path("examples")/era/"q2.json"))
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(private/era/"exam",pins)["q2.exam.json"])
        rows = result[name] = []
        base = outcomes(order,bindings.render(order,models[name]),cases)
        require(base is not None,"unavailable baseline")
        for change,model in variants(name,models):
            text = bindings.render(order,model)
            public = branching.trace(order,instruments.incident(order,text))
            passed = outcomes(order,text,cases)
            require(passed is not None and public["calls"],"incomplete observation")
            rows.append(dict(change=change,model=version(model),product=version(text),
                             altered=sorted(k for k in model if model[k]!=models[name][k]),
                             public=len(public["passed"]),passed=len(passed),
                             gained=len(passed-base),lost=len(base-passed)))
        require(sum(not r["altered"] for r in rows)==1,"missing control")
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
