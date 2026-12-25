"""Matched production readout and optional joint blind grading of old and new editions."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, save_new, version
from study_length import capture
from studio_evidence import opinions


def compare():
    before, a, x = capture("e83","longtrial")
    after, b, y = capture("e85","exhibit")
    prefixes, usage = [], {}
    for era,mode in (("e83","longtrial"),("e85","exhibit")):
        with ZipFile(Path("records",era,mode+".zip")) as z:
            events = map(decode,z.read("repeat/runs/job/events.jsonl").splitlines())
            calls = [e["details"] for e in events if e["event"]=="Inference"]
            prefixes.append([version([c[k] for k in ("message","response","device","seed","maximum")])
                             for c in calls[:3]])
            data = decode(z.read("repeat/runs/job/g3.json"))["material"]
            items = data["attempts"]
            usage[era] = [dict(candidate=r["candidate"],table=f.get("table"),
                               included=bool(f.get("interpretation")),
                               selected=r["number"]==items[-1]["selected"])
                          for r in items for f in [r.get("development",{}).get("finding",{})]]
    return dict(before=a,after=b,first_calls=prefixes,matched=before==after and x==y and
                prefixes[0]==prefixes[1],usage=usage)


def union(base):
    merged = {}
    for era in ("e83","e85"):
        packet = decode(read(base/era/"blind.json"))
        for k,item in packet.items():
            require(merged.setdefault(k,item)==item,"different packet")
    return merged


def joint(base, action):
    root = base/"e85"
    batch = union(base)
    if action=="make":
        save_new(root/"joint.json",encode(batch))
        return
    require(decode(read(root/"joint.json"))==batch,"changed batch")
    ballots = [decode(read(root/f"joint-{k}.json")) for k in ("a","b")]
    for vote in ballots:
        require(vote.keys()==batch.keys() and all(type(x["accept"]) is bool and x["reason"]
                                                   for x in vote.values()),"invalid vote")
    packets = decode(read(root/"blind.json"))
    if action=="split":
        for k,vote in zip("ab",ballots):
            save_new(root/f"review-{k}.json",encode({code:vote[code] for code in packets}))
        return
    require(action=="score","unknown action")
    old = {}
    existing = opinions(base/"e83"/"exam",display=old)
    fresh = opinions(root/"exam")
    require(all(all(v[code]==vote[code] for code in packets)
                for v,vote in zip(fresh,ballots)), "different votes")
    return dict(packets=version(batch),ballots=[version(v) for v in ballots],
                decisions={key:dict(old=[v[key]["accept"] for v in existing] if key in old else None,
                                    joint=[v[key]["accept"] for v in ballots],current=key in packets)
                           for key in batch})


if __name__=="__main__":
    outcome = compare() if len(sys.argv)==1 else joint(Path(sys.argv[1]),sys.argv[2])
    if outcome is not None:
        sys.stdout.buffer.write(encode(outcome))
