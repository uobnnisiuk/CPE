"""Post-production only. How often would order-local checks reject a valid design?"""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import ground, lab_worker
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from study_outcome import receipts


def compare(private):
    out = {}
    for era in ("e141","e142"):
        root = Path("records")/era
        pins = decode(read(Path("examples")/era/"criteria.json"))
        for name,pin in pins.items():
            raw = read(private/era/"exam"/name)
            require(digest(raw)==pin,"wrong sealed data")
            valid = decode(raw)
            k = name.split(".")[0]
            order,data,_ = receipts(root,"groundcase",k)
            graph = Lineage(**data["trial_graph"])
            graph.check()
            report = []
            for node in ordered(graph):
                if node["kind"]!="source-test":
                    continue
                value = node["value"]
                require(value["request"]==version(order),"request")
                counts = Counter()
                for design in valid:
                    xs = [design[key] for key in order["fields"]]
                    raw = lab_worker.run({"probe.py":value["source"]},"probe",xs)
                    answer = ground.checks(raw)
                    counts["unmeasured" if not answer else
                           "allowed" if all(answer.values()) else "rejected"] += 1
                report.append(dict(apparatus=version(node),valid_examples=len(valid),counts=counts))
            out[k] = report
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare(Path(sys.argv[1]))))
