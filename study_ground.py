"""Post-seal linkage and false decisions. No production module imports this file."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.design import read_design
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from study_outcome import receipts


def compare(order, data, accepted):
    if not data:
        return dict(status="no material")
    graph = Lineage(**data["trial_graph"])
    graph.check()
    drafts = data["attempts"]
    current = read_design(order,drafts[0]["text"])
    assignments = dict(current=current)
    batches,rows,samples = {},[],[]
    resolution = None
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="formulation" and v["result"]["status"]=="sat":
            model = v["result"]["model"]
            assignments["revised" if samples else "witness"] = {k:model[k] for k in order["fields"]}
        elif kind=="source-case":
            tag,result = v["label"],v["result"]
            samples.append(version(node))
            if tag=="computed":
                assignments["computed"] = assignments["replay"] = result
                continue
            require(v["row"]==assignments[tag],"wrong disputed assignment")
            group = batches.setdefault(v["apparatus"],{})
            require(tag not in group,"duplicate sample")
            group[tag] = result
            rows.append(dict(test=len(batches),subject=tag,valid=v["row"] in accepted,
                             supports=all(result.values()) if result else None))
        elif kind=="resolution":
            require(resolution is None and v["samples"]==samples and
                    v["base"]==drafts[0]["candidate"],"incorrect decision base")
            resolution = v
    if resolution is None:
        require(not samples,"missing resolution")
        return dict(status="not triggered",first_valid=current in accepted)
    choice,reason = resolution["choice"],resolution["reason"]
    target = assignments[choice]
    final = read_design(order,data["current"])
    require(final==target,"decision not installed")
    if choice!="current":
        require(len(drafts)==2 and read_design(order,drafts[1]["text"])==target,"projection")
    else:
        require(len(drafts)==1,"unexpected change")
    def supports(tag):
        return bool(last.get(tag)) and all(last[tag].values())
    last = list(batches.values())[-1] if batches else {}
    if choice in ("revised","computed"):
        key = "revised" if choice=="revised" else "replay"
        require(supports(key) and all(not v or set(v)==set(last[key]) for v in last.values()),
                "unsubstantiated retest")
    if reason=="projection contradicted":
        require(choice=="current" and supports("current") and last["witness"]
                and not supports("witness") and set(last["current"])==set(last["witness"]),
                "missing evidence to retain")
    if reason=="no counterexample to the projection":
        require(choice=="witness" and supports(choice) and last["current"]
                and set(last["current"])==set(last[choice]),"unconfirmed comparison")
    return dict(status=reason,choice=choice,samples=rows,valid={k:v in accepted
                for k,v in assignments.items() if k!="replay"},installed_valid=final in accepted)


def study(era,exam):
    require(era in ("e141","e142"),"cohort")
    root = Path("records")/era
    pins = decode(read(Path("examples")/era/"criteria.json"))
    output = {}
    for name,pin in pins.items():
        raw = read(exam/name)
        require(digest(raw)==pin,"changed criteria")
        key = name.split(".")[0]
        order,data,calls = receipts(root,"groundcase",key)
        other,_,baseline = receipts(root,"translate",key)
        require(other==order,"different order")
        same = 0
        for a,b in zip(calls,baseline):
            if any(a[k]!=b[k] for k in ("node","message","response","seed","maximum")):
                break
            same += 1
        outcome = compare(order,data,decode(raw))
        output[key] = dict(common_calls=same,comparison=outcome)
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1],Path(sys.argv[2]))))
