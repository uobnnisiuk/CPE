"""Matched observations for the entire equipment cycle. No production decisions."""
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require
from cpe.studio import compose, instruments, links
from cpe.studio.work import content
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
                        ("e74x","make","logic"),("e74x","make","story"),
                        ("e74x","compose","logic"),("e74x","compose","story")]:
        with ZipFile("records/"+era+"/"+arm+".zip") as z:
            root = key+"/runs/job/"
            work = decode(z.read(root+"g3.json"))["material"]
            events = list(map(decode,z.read(root+"events.jsonl").splitlines()))
            row = out["postflight"]["/".join((era,arm,key))]
            calls = [e["details"] for e in events if e["event"]=="Inference"]
            row["nodes"] = [e["node"] for e in calls]
            for call in calls:
                if call["node"] == "commission" and call.get("response"):
                    row["choice"] = links.read_reply(call["response"]["text"], ["method"])
            if work:
                ws = work["workspace"]
                row["draft_checks"] = [v["check"]["verdict"] for v in ws["versions"]]
                row["layout_advice"] = sum(x["operation"]=="layout" for x in ws["history"])
            if work and row.get("route")=="outline":
                order = decode(z.read(key+"/input.json"))
                candidates = [compose.render(order,c["response"]["text"]) for c in calls
                              if c["node"] in ("draft","revise") and
                              c["message"]["format"]=="json" and c.get("response")]
                row["assembled_current"] = any(d and content(d,order)==work["current"] for d in candidates)
                row["words"] = sum(len(l.partition("[")[0].split()) for l in work["current"].splitlines())
            if work and row.get("route")=="compute":
                require("calculate" in row["nodes"], "missing computation")
                row["handoff"] = []
                for step in ws["history"]:
                    obs = step["observation"]
                    if step["operation"] != "enumerate" or obs["status"] != "observed":
                        continue
                    source = ws["shelf"][step["detail"]]
                    source = source.replace("def trial(_adapter_input):", "def trial():", 1)
                    text = next(c["message"]["text"] for c in calls if c["node"]=="draft")
                    row["handoff"].append(dict(full_program=source in text,
                                                observation=instruments.compact(obs) in text))
    from quarantine_e73 import add_stops
    add_stops(out)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
