"""Independent post-trial accounting on the published E66 fixtures. Never imported by production."""
import csv
from io import StringIO
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require


def count():
    root = Path("records/e66")
    results = decode(read(root/"results.json"))
    def records(s):
        return list(csv.DictReader(StringIO(s)))

    plan = decode(read(Path("examples/e66/plan.json")))["files"]
    original = {}
    for route in records(plan["routes.csv"]):
        rides = [r for r in records(plan["rides.csv"])
                 if r["routeid"]==route["routeid"] and r["service"]=="public"]
        capacity = int(route["bays"])
        missed = [max(0,int(r["bikes"])-capacity) for r in rides]
        added = sum(min(m,4) for m in missed)
        original[route["route"]] = [capacity,len(rides),sum(missed),added,round(added/len(rides),2)]
    out = dict(recomputed=original, comparisons={})
    for mode in results["arms"]:
        with ZipFile(root/(mode+".zip")) as z:
            def final(key):
                return decode(z.read(key+"/runs/job/g3.json"))["material"]["current"]
            packet = decode(final("plan").encode())
            rows = records(packet["table.csv"])
            received = {row["route"]:[float(n) for column,n in row.items() if column!="route"] for row in rows}
            require(len(rows)==len(original) and original.keys()==received.keys(), "scope")
            guide = final("guide").splitlines()
            out["comparisons"][mode] = dict(lines=len(guide),
                words=sum(len(line.partition("[")[0].split()) for line in guide),
                incorrect_routes=[k for k,v in received.items() if v!=original[k]],
                received=received)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(count()))
