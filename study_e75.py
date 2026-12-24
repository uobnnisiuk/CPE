"""Closed-archive comparison with the E74 baseline, with no feedback to production."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio.lineage import Lineage
from cpe.studio.instruments import compact
from cpe.studio.rehearsal import window
from trace_actions import compare


def study():
    root = Path("records/e75")
    ref = compare(("e74x","compose","logic"), ("e75","rehearse","logic"))
    order = decode(read(Path("examples/e75/logic.json")))
    with ZipFile(root/"rehearse.zip") as archive:
        work = decode(archive.read("logic/runs/job/g3.json"))["material"]
        events = list(map(decode,archive.read("logic/runs/job/events.jsonl").splitlines()))
    report = decode(read(root/"results.json"))["arms"]["rehearse"]["logic"]
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    probes = [e["details"]["result"] for e in events if e["event"]=="Tool"]
    ref["same_first"] = (version(work["first"]) == ref["before"]["first"])
    ref["first_accepted"] = report["grades"]["first"]["passed"]
    ref["nodes"] = [c["node"] for c in calls]
    if "trial_graph" in work:
        graph = Lineage(**work["trial_graph"])
        graph.check()
        def value(kind):
            row, = [v["value"] for v in graph.nodes.values() if v["kind"]==kind]
            return row
        require(value("order")==version(order), "order")
        source, measurement = (value(k) for k in ("measurement","probe"))
        a,b = source["observation"],measurement["observation"]
        require(a in probes and b in probes and version(source["source"])==a["source"]
                and version(measurement["source"])==b["program"], "unbound calculation")
        require(window(order,a)==value("design")==b["points"], "different points")
        prompt = calls[-1]["message"]["text"]
        ref.update(points=b["points"], response=b["status"], old_claim_absent=work["first"].strip() not in prompt,
                   plan_absent=work["workspace"]["shelf"]["n1"] not in prompt,
                   first_observation=compact(a["result"]) in prompt,
                   second_observation="pairs" in b and compact(b["pairs"]) in prompt,
                   stored_answer=value("candidate")==version(work["current"]))
    return ref


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study()))
