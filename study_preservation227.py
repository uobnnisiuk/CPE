"""Replay every previously delivered local run through both new controllers.

This repeats actual public exercises and the technical gate. Historical private
acceptance attaches to the identical shipped bytes, not a newly issued permit.
"""
from pathlib import Path
import sys

from cpe.plant import decode,digest,encode,read,require,version
from study_outcome import receipts
from study_prefix223 import assemble


def review():
    results = {}
    for key,row in decode(read(Path("records/e227/opportunity.json")))["rows"].items():
        if not row["old_delivered"]:
            continue
        era,job,mode = key.split("/")
        root = Path("records")/era
        order,old,calls = receipts(root,mode,job)
        item = decode(read(root/"results.json"))["arms"][mode][job]
        shipped = read(root/"products"/mode/job/"runs/dispatch"/item["file"])
        grade = item["grades"]["current"]
        require(grade["passed"] and digest(shipped)==grade["product"]
                and shipped==old["current"].encode(),"shipped artifact")
        result = results[key] = dict(shipped=digest(shipped))
        for style in ("redirect","evidence"):
            if row[style]["status"]!="same":
                result[style] = None  # do not reuse a reply after a changed request
                continue
            recorded = [dict(event="Inference",details=c) for c in calls]
            evidence = assemble(order,"base"+style+mode[-1],recorded)
            require(evidence["product"]==version(old["current"]),"changed product")
            result[style] = evidence["costs"]
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review()))
