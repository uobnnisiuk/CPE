"""Rebuild the 2x2 comparison from sealed releases and their actual G3 inputs."""
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import experience, workshop
from study_candidates182 import delivery
from study_capacity176 import compare, measure
from study_capacity179 import SEEDS, paired, summarize
from study_outcome import receipts
from study_workshop import Lineage, ordered


STYLES = ("alone","guide","unit","prep")
MODES = ["base"+v+"a" for v in STYLES]+["base"+v+"b" for v in reversed(STYLES)]
KEYS = ["q1","q2","q3"]
PAIRS = (("alone","guide"),("unit","prep"),("alone","unit"),("guide","prep"))


def binding(root,mode,key):
    order, data, calls = receipts(root,mode,key)
    card = experience.prepared(order) if mode[4:-1] in ("guide","prep") else None
    initial = experience.advise(card,dict(format="python",text=workshop.brief(order).replace("<|","< |")))
    edits = []
    if data:
        graph = Lineage(**data["trial_graph"])
        graph.check()
        nodes = list(ordered(graph))
        attached = [n["value"] for n in nodes if n["kind"]=="preparation"]
        require(attached==([card] if card else []),"preparation not bound")
        if mode[4:-1] in ("unit","prep"):
            # Scope addresses the original request, G2 the actual prefixed message.
            scopes = [n["value"] for n in nodes if n["kind"]=="scope"]
            retries = [c for c in calls if c["node"]=="retry" and c["state"]=="ok"]
            for scope,call in zip(scopes,retries,strict=True):
                msg = call["message"]
                raw = dict(msg, text=msg["text"].removeprefix(card["advice"]+"\n")) if card else msg
                require(version(raw)==scope["message"] and msg==experience.advise(card,raw)
                        and version(call["response"]["text"])==scope["response"],"unbound repair")
                edits.append(dict(target=scope["unit"], original=scope["message"], sent=version(msg)))
    for c in calls:
        if c["node"]=="draft" or mode[4:-1] in ("alone","guide"):
            require(c["message"]==initial,"direct draft drift")
        require(c["message"]["text"].startswith(experience.SCAN["advice"]+"\n")==bool(card),
                "method outside assigned condition")
    return dict(card=card["revision"] if card else None, messages=len(calls),
                edits=edits,captured=data is not None)


def report(root, *, styles=STYLES, modes=MODES, keys=KEYS, pairs=PAIRS, bind=binding):
    """Use a prespecified release layout. The defaults reproduce E193."""
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    arms = results["arms"]
    require(campaign["modes"]==modes and arms.keys()==set(modes)==results["archives"].keys(),
            "arm coverage")
    sequence = schedule(modes,keys)
    orders = {key: dict(arms={}, pairs={}) for key in keys}
    signatures, inputs, shared = {}, {}, {}
    for mode in modes:
        path = root/(mode+".zip")
        require(digest(read(path))==results["archives"][mode] and arms[mode].keys()==set(keys),
                "archive or order coverage")
        with ZipFile(path) as archive:
            for key in keys:
                row,sig,pin,kind,objective = measure(root, archive, campaign["cohort"],
                                                     mode,key,arms[mode][key])
                require(kind=="library" and pin==inputs.setdefault(key,pin)
                        and row["sequence"]==sequence[mode,key]
                        and objective["seed"]==SEEDS[mode[-1]]
                        and objective["limits"]["calls"]==5,"unmatched job")
                for field in ("installation","limits"):
                    require(shared.setdefault(field,objective[field])==objective[field],
                            "different equipment or budget")
                row["binding"] = bind(root,mode,key)
                orders[key]["arms"][mode] = row
                signatures[key,mode] = sig
    counts = {m:summarize([o["arms"][m] for o in orders.values()]) for m in modes}
    combined = {style:delivery(orders,style) for style in styles}
    for style,group in combined.items():
        group["delivered_by_120s"] = sum(r["delivered"] and r["resources"]["wall_ns"]<=120*10**9
            for o in orders.values() for m,r in o["arms"].items() if m[4:-1]==style)
    comparisons = {}
    for suffix,seed in SEEDS.items():
        results_for_seed = comparisons[str(seed)] = {}
        for left,right in pairs:
            a,b = ["base"+style+suffix for style in (left,right)]
            tag = left+"-"+right
            results_for_seed[tag] = paired(orders,signatures,counts,a,b)
            equal = [k for k in orders if signatures[k,a]["product"] is not None
                     and signatures[k,a]["product"]==signatures[k,b]["product"]]
            results_for_seed[tag]["same_product"] = equal
            for key,order in orders.items():
                order["pairs"].setdefault(str(seed),{})[tag] = compare([signatures[key,a],signatures[key,b]])
    overall = summarize([r for o in orders.values() for r in o["arms"].values()])
    return dict(orders=orders,totals=counts,combined=combined,overall=overall,paired=comparisons,**shared)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
