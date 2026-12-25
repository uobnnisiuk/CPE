"""Optional offline repeat ratings. Cannot produce permits or alter production files."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version


def measure(root):
    source = decode(read(Path("records/e82/readings.json")))
    require(source["paired"],"unmatched experiments")
    batch = decode(read(root/"joint.json"))
    ballots = [decode(read(root/f"joint-{letter}.json")) for letter in "ab"]
    require(len(batch)==2 and all(set(b)==set(batch) for b in ballots),"incomplete review")
    items = {}
    for mode in ("discover","occlude"):
        row = source[mode]
        ids = [k for k,v in batch.items() if v["product"]==row["candidate"]]
        require(len(ids)==1, "unmatched candidate")
        key = ids[0]
        require(version(batch[key]["input"])==source["first"]["order"]
                and digest(batch[key]["rubric"].encode())==source["first"]["exam"],"unmatched standard")
        votes = [b[key]["accept"] for b in ballots]
        require(all(type(v) is bool for v in votes),"unusable vote")
        items[mode] = dict(original=row["grade"]["votes"],joint=votes,product=row["grade"]["product"])
    return dict(batch=version(batch),ballots=[version(b) for b in ballots],items=items)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(measure(Path(sys.argv[1]))))
