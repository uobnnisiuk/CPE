"""Sealed records only. Diagnose early exits with the original isolated enumerator."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import finite, ground
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from study_outcome import receipts


def adapt(source):
    # Preserve the generator body. Reject non-boolean, empty and malformed reports.
    require(source.startswith(ground.HEADER),"unexpected entry")
    return """def probe(xs):
    report = predicate(xs)
    if not isinstance(report,dict) or not 1<=len(report)<=32:
        return {}
    for key,value in report.items():
        if not isinstance(key,str) or not key.strip() or len(key)>100 or chr(60)+"|" in key:
            return {}
        if not isinstance(value,bool):
            return {}
    return {"all":all(report.values())}

def predicate(xs):
"""+source.removeprefix(ground.HEADER)


def compare(private,eras):
    results = {}
    for era in eras:
        root = Path("records")/era
        pins = decode(read(Path("examples")/era/"criteria.json"))
        modes = decode(read(root/"campaign.json"))["modes"]
        for name,pin in pins.items():
            raw = read(private/era/"exam"/name)
            require(digest(raw)==pin,"changed private set")
            allowed,key = decode(raw),name.split(".")[0]
            for mode in modes:
                order,data,_ = receipts(root,mode,key)
                if not data:
                    continue
                graph = Lineage(**data["trial_graph"])
                graph.check()
                index = 0
                for node in ordered(graph):
                    if node["kind"]!="sweep":
                        continue
                    index += 1
                    v = node["value"]
                    if v["result"]["ok"]:
                        continue
                    program = graph.get(v["predicate"])["value"]
                    axes = graph.get(v["domain"])["value"]["axes"]
                    require(program["request"]==version(order) and program["domain"]==v["domain"],
                            "changed program")
                    src = adapt(program["source"])
                    result = finite.sweep(src,axes)
                    row = dict(source=version(program["source"]),original=v["result"]["error"],
                               available=result["ok"])
                    if result["ok"]:
                        val = result["value"]
                        first = val["first"]
                        row.update(matched=val["matched"],examined=val["visited"],first_valid=(
                            dict(zip(order["fields"],first,strict=True)) in allowed if first else None))
                    else:
                        row.update(error=result["error"])
                    results[f"{era}/{key}/{mode}/{index}"] = row
    return results


if __name__=="__main__":
    for text,valid in [('{"x":1}',False),('{}',False),('{" ":True}',False),
                       ('{"x":True} if xs[0] else {"y":False}',True)]:
        reply = finite.sweep(adapt(ground.HEADER+'    return '+text),[[0,1]])
        require(reply["ok"]==valid and (not valid or reply["value"]["first"]==[1]),"control")
    sys.stdout.buffer.write(encode(compare(Path(sys.argv[1]),sys.argv[2:])))
