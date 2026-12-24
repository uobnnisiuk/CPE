"""Follow a failed reconstruction through a switch of method, after independent review."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio import witnesses
from trace_actions import compare


def trace():
    out = compare(("e75","rehearse","logic"), ("e76","capture","logic"))
    with ZipFile("records/e76/capture.zip") as z:
        ws = decode(z.read("logic/runs/job/g3.json"))["material"]
        events = list(map(decode,z.read("logic/runs/job/events.jsonl").splitlines()))
    row = decode(read(Path("records/e76/results.json")))["arms"]["capture"]["logic"]
    out.update(first_accepted=row["grades"]["first"]["passed"],
               changed=ws["first"]!=ws["current"], same_first=out["before"]["first"]==version(ws["first"]))
    graph = Lineage(**ws["trial_graph"])
    graph.check()
    grouped = {v["kind"]:v["value"] for v in graph.nodes.values()}
    out["recovery"] = "witnesses" in grouped
    if not out["recovery"]:
        return out
    obs = grouped["measurement"]["observation"]
    measured = grouped["witnesses"]
    probes = [e["details"]["result"] for e in events if e["event"]=="Tool"]
    require(grouped["probe"]["observation"]["status"]=="unavailable", "trigger")
    for name in ("measurement","probe","witnesses"):
        item = grouped[name]
        require(version(item["source"]) == item["observation"]["source" if name=="measurement" else "program"]
                and item["observation"] in probes, "observation")
    text = next(e["details"]["message"]["text"] for e in events if e["event"]=="Inference"
                and e["details"]["node"]=="rederive")
    out.update(usable=measured["usable"], runs=sum(r.get("runs",0) for r in probes))
    if measured["usable"]:
        pairs = measured["observation"]["pairs"]
        require(witnesses.display(measured,obs) in text,"not supplied")
        out.update(points=len(pairs),examples=sum(v is not None for k,v in pairs),
                   equations=witnesses.additive(pairs),supplied=True)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(trace()))
