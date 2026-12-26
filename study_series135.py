"""Count paired orders once. The different controllers are not a single treatment."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from study_realization import study


def compare(last=135):
    require(last in (135,136),"study range")
    totals = {"control":Counter(),"proposal":Counter()}
    orders = {}
    for n in range(133,last+1):
        era = "e"+str(n)
        root = Path("records")/era
        result = study(era)
        require(result==decode(read(root/"realization.json")),"changed study")
        first,second = decode(read(Path("examples")/era/"manifest.json"))["modes"]
        for key,row in result["orders"].items():
            require(row["matched"],"different first draft")
            a,b = (row["arms"][name] for name in (first,second))
            require(a["first"] is b["first"] and type(a["first"]) is bool,"unpaired grades")
            orders[key] = dict(era=era,initial=a["first"],control=a["delivered"],
                    proposal=b["delivered"],new=not a["first"] and not a["delivered"] and b["delivered"],
                    lost=a["delivered"] and not b["delivered"])
            for side,data in zip(totals.values(),[a,b],strict=True):
                side.update(orders=1,first=int(data["first"]),delivered=int(data["delivered"]),
                            recovered=int(not data["first"] and data["delivered"]),
                            initial_lost=int(data["first"] and not data["delivered"]),
                            missed=int(bool(data["passed"]) and not data["delivered"]))
        for side,mode in zip(totals.values(),[first,second],strict=True):
            side.update(result["resources"][mode])
    require(len(orders)==3*(last-132),"coverage")
    return dict(orders=orders,totals=totals)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare(*map(int,sys.argv[1:]))))
