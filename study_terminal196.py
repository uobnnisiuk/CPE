"""Offline first opportunity only. No replacement of an actual draft or release."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio.instruments import incident
from cpe.studio.interventions import trim_unused
from cpe.studio.work import content
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts


def report(root,private):
    rows = {}
    for era in ("e193","e196"):
        path = root/era
        releases = decode(read(path/"results.json"))
        bank = snapshot(private/era/"exam",releases["criteria"])
        changes = rows[era] = {}
        for mode,group in releases["arms"].items():
            for key,result in group.items():
                order,data,calls = receipts(path,mode,key)
                if not data:
                    continue
                for d in data["attempts"]:
                    if d["screen"]["errors"]!=["ValueError unused helper"]:
                        continue
                    original = d["text"]
                    check = incident(order,original)
                    require(check==d["screen"] and digest(original.encode())==
                            result["grades"]["trial"+str(d["number"])]["product"],"changed refusal")
                    proposal = trim_unused(order,original,check)
                    require(proposal is not None,"no reduction")
                    source = content(proposal,order)
                    screen = incident(order,source)
                    independent = outcomes(order,source,decode(bank[key+".exam.json"]))
                    changes[mode+"-"+key] = dict(before=digest(original.encode()),
                        after=digest(source.encode()),number=d["number"],at=d["calls"],
                        later=len(calls)-d["calls"],public=screen["verdict"],
                        passed=len(independent) if independent is not None else None)
                    break
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]),Path(sys.argv[2]))))
