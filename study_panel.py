"""E83 measurement controls. Evaluators receive only the shuffled packet mapping."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio.inspection import inspect
from studio_evidence import opinions


def prepare(root):
    packets = {}
    opinions(root/"exam", display=packets)
    sample = next(iter(packets.values()))
    require(all(r["input"]==sample["input"] and r["rubric"]==sample["rubric"]
                for r in packets.values()),"different criteria")
    references = decode(read(root/"panel-controls.json"))
    require([r["expected"] for r in references]==[True,True,False,False],"reference classes")
    controls = {}
    for r in references:
        body = r["product"]
        require(inspect(sample["input"],body)["verdict"]=="Pass", "reference outside contract")
        packet = dict(sample,product=body)
        controls[version(packet)] = (packet,r["expected"])
    original = {version(packet):k for k,packet in packets.items()}
    panel = {version(packet):packet for packet in packets.values()}
    panel.update({k:v[0] for k,v in controls.items()})
    require(len(panel)==len(packets)+4,"duplicate")
    return panel, original, controls


def score(root):
    panel, originals, controls = prepare(root)
    require(panel==decode(read(root/"panel.json")), "panel changed")
    votes = opinions(root/"exam")
    rows = []
    for tag in ("a","b"):
        vote = decode(read(root/("panel-"+tag+".json")))
        require(vote.keys()==panel.keys() and all(type(x["accept"]) is bool and x["reason"]
                                                  for x in vote.values()),"panel ballot")
        rows.append(vote)
    def decisions(key):
        return [row[key]["accept"] for row in rows]
    results = {k:dict(expected=ref, votes=decisions(k)) for k,(_,ref) in controls.items()}
    original = {k:dict(first=[v[key]["accept"] for v in votes], second=decisions(k))
                for k,key in originals.items()}
    return dict(packets=version(panel), ballots=[version(r) for r in rows],
                references=results, repeats=original,
                false_accept=sum(sum(row["votes"]) for row in results.values() if not row["expected"]),
                false_reject=sum(2-sum(row["votes"]) for row in results.values() if row["expected"]),
                disagree=sum(len(set(decisions(k)))>1 for k in panel))


if __name__=="__main__":
    root = Path(sys.argv[1])
    if sys.argv[2:]==["--prepare"]:
        save_new(root/"panel.json",encode(prepare(root)[0]))
    else:
        sys.stdout.buffer.write(encode(score(root)))
