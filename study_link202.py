"""Diagnostic only. Does an alternate binding already supply the missing output?

The naming convention is a researcher hypothesis on known answers. Reject
disconnected names and partial trials. No grade can influence the composition.
"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, folding, instruments, interventions
from cross_lines202 import joined
from study_outcome import receipts

ROOT = Path("records/e202")


def trial(order,text):
    check = instruments.incident(order,text)
    observed = branching.trace(order,check)
    units = branching.files(text,observed["calls"])
    return dict(text=text,trace=observed,units=units)


def complete(candidate):
    groups = {}
    for row in candidate["trace"]["conditions"]:
        groups.setdefault(row["name"],[]).append(row["result"]=="passed")
    return {key for key,group in groups.items() if all(group)}


def plans():
    data = decode(read(ROOT/"arrays.json"))
    for tag,sample in data.items():
        key,seed = tag.split("-")
        order,book,_ = receipts(ROOT,"baseemit"+seed,key)
        kept = book["attempts"][book["attempts"][-1]["selected"]-1]
        reply, = [e["details"]["response"]["text"] for e in sample["events"] if e["event"]=="Inference"]
        fields = joined(reply)
        names = [api["name"] for api in order["api"]]
        links = {"out_"+name:name+"_list" for name in names}
        if not fields or not all(name+" = []" in fields["init"].splitlines() for name in links.values()):
            yield tag,order,None
            continue
        text = folding.render(order,{**fields,**links})
        donor = trial(order,text)
        require(donor["units"] and donor["trace"]["calls"]["part_1"]["uses"]==[]
                and "part_1" not in kept["units"],"ambiguous composition")
        # Keep every already complete API. Connect only a whole newly
        # witnessed API and its direct, self-contained dependency.
        gains = complete(donor)-complete(kept)
        require(gains and all(donor["trace"]["calls"][api]["uses"]==["part_1"] for api in gains),
                "not witnessed")
        joined_text = interventions.transfer(order,kept,donor,gains|{"part_1"})
        combined = trial(order,joined_text)
        yield tag,order,dict(reused=sorted(complete(kept)),connected=sorted(gains),
                             kept=kept,donor=donor,combined=combined)


def study(exam=None):
    # Freeze and check every proposed output before consulting any grade.
    work = list(plans())
    result = {}
    if exam:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    for tag,order,entry in work:
        if not entry:
            result[tag] = dict(binding="unavailable")
            continue
        row = result[tag] = dict(reused=entry["reused"],connected=entry["connected"])
        for mode in ("kept","donor","combined"):
            candidate = entry[mode]
            item = row[mode] = dict(text=candidate["text"],product=version(candidate["text"]),
                                    public=candidate["trace"]["passed"])
            if exam:
                tests = decode(bank[tag.split("-")[0]+".exam.json"])
                passed = outcomes(order,candidate["text"],tests)
                item["independent"] = None if passed is None else len(passed)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
