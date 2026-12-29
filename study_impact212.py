"""Check where the first divergence actually occurs, including abstention and early exit."""
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import bridge, construct, composition, pool
from cpe.studio.comparison import OPERATING
from study_capacity176 import compare, measure
from study_outcome import receipts


def opportunity(order,d):
    if d["screen"]["verdict"]=="Pass":
        return "public complete"
    if not d["units"]:
        return "no executable structure"
    task = construct.frontier(order,d)
    if not task or not pool.complete(d).intersection(task[2]):
        return "no publicly supported independent supplier"
    job = bridge.opportunity(order,d)
    if not job:
        return "no alignment"
    if sum(len(e["xs"]) for e in job["examples"])>256:
        return "oversize"
    options = composition.matches(job)
    if options is None:
        return "too many alternatives"
    return "operator matches" if options else "missing composition"


def report(root,paired=False):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    modes = campaign["modes"]
    groups = [("base","a"),("base","b")]
    if not paired:
        groups.append(("large","a"))
    styles = ("unit","adapt") if paired else ("alone","unit","adapt")
    expected = {size+s+suffix for size,suffix in groups for s in styles}
    require(len(modes)==len(expected) and expected==set(modes)==results["archives"].keys()==results["arms"].keys(),
            "incomplete comparison")
    rows, signatures,limits, inputs, profiles, logs, products = {},{},{},{},{},{},{}
    for mode in modes:
        size,style,seed = OPERATING[mode]
        path = root/(mode+".zip")
        require(digest(read(path))==results["archives"][mode] and results["arms"][mode].keys()=={"q1"},
                "archive coverage")
        with ZipFile(path) as archive:
            row,sig,pin,kind,obj = measure(root,archive,campaign["cohort"],mode,"q1",results["arms"][mode]["q1"])
        require(obj["seed"]==seed and pin==inputs.setdefault("common",pin) and kind=="library"
                and obj["installation"]==profiles.setdefault(size,obj["installation"])
                and obj["limits"]==limits.setdefault("common",obj["limits"]),"equipment or order")
        signatures[mode] = sig
        order,book,calls = receipts(root,mode,"q1")
        logs[mode] = [(c["seed"],version(c["message"]),c.get("maximum"),
                       version(c.get("response"))) for c in calls]
        products[mode] = []
        dlist = book["attempts"] if book else []
        for trial,d in zip(row["trials"],dlist,strict=True):
            products[mode].append((version(d["text"]),d["selected"],version(d["screen"])))
            trial.update(opportunity=opportunity(order,d),layout=d["trace"]["calls"],
                         gained=d["added"],lost=d["lost"],source=version(d["text"]))
        nodes = book["trial_graph"]["nodes"] if book else {}
        row["interventions"] = {kind:[n["value"] for n in nodes.values() if n["kind"]==kind]
                                for kind in ("trimming","reduction","handoff","connection")}
        for rec in row["interventions"]["handoff"]:
            require(sum(x[1]==rec["message"] for x in logs[mode])==1,"unbound choice")
        rows[mode] = row

    def shared(a,b):
        return next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))

    pairs = {}
    for size,suffix in groups:
        group = [size+s+suffix for s in styles]
        first = compare([signatures[m] for m in group])
        unit,adapt = group[-2:]
        pairs[size+suffix] = dict(first=first,common_calls=shared(logs[unit],logs[adapt]),
             common_drafts=shared(products[unit],products[adapt]),
             shipped=[m for m in group if rows[m]["delivered"]])
    if paired:
        return dict(models=profiles,limits=limits,arms=rows,pairs=pairs)
    return dict(models=profiles,limits=limits,arms=rows,pairs=pairs,
                across_equipment=compare([signatures[m] for m in modes if m.endswith("a")]))


if __name__=="__main__":
    require(sys.argv[2:] in ([],["--paired"]),"comparison design")
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]),bool(sys.argv[2:]))))
