"""Matched observations for the entire equipment cycle. No production decisions."""
import sys

from cpe.plant import decode, encode, require
from study_e69 import reconcile
from study_e73 import inspect
from trace_actions import compare


def study():
    pairs = {"e70x":("mirror","loom"), "e71":("wide","compose"),
             "e72":("prior","pattern"), "e74x":("compose","make")}
    known = {"e70","e71x","e73","e73x","e74"}
    phases = ["e70","e70x","e71","e71x","e72","e73","e73x","e74","e74x"]
    out = reconcile(phases,known,pairs,inspect,{})
    out["known_returns"] = [compare(("e71","compose",key),("e74","make",key))
                            for key in ("reasoning","copy")]
    out["transfer"] = [compare(("e74x","compose",key),("e74x","make",key))
                       for key in ("logic","story")]
    for era,arm,key in [("e74","make","reasoning"),("e74","make","copy"),
                        ("e74x","make","logic"),("e74x","make","story")]:
        from zipfile import ZipFile
        with ZipFile("records/"+era+"/"+arm+".zip") as z:
            root = key+"/runs/job/"
            work = decode(z.read(root+"g3.json"))["material"]
            events = list(map(decode,z.read(root+"events.jsonl").splitlines()))
            row = out["postflight"]["/".join((era,arm,key))]
            calls = [e["details"] for e in events if e["event"]=="Inference"]
            row["nodes"] = [e["node"] for e in calls]
            if work and row.get("route")=="outline":
                from cpe.studio.compose import render
                order = decode(z.read(key+"/input.json"))
                candidates = [render(order,c["response"]["text"]) for c in calls
                              if c["message"]["format"]=="json" and c.get("response")]
                row["assembled_current"] = work["current"] in candidates
                row["words"] = sum(len(l.partition("[")[0].split()) for l in work["current"].splitlines())
            if work and row.get("route")=="compute":
                require("calculate" in row["nodes"], "missing computation")
    from quarantine_e73 import add_stops
    add_stops(out)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
