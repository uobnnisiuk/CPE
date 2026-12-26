"""Reconcile paired orders, actual inputs and diagnostic costs after per-tag replay."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require


def data(era,name):
    return decode(read(Path("records")/era/(name+".json")))


def report():
    totals, observed = Counter(), {}
    by_arm=defaultdict(Counter)
    cohorts={}
    all_orders = {}
    diag=data("e117","diagnostic")
    unique={}
    for i in range(114,120):
        era=f"e{i}"
        manifest=decode(read(Path("examples")/era/"manifest.json"))
        receipts=data(era,"workshop")["orders"]
        grades,process=data(era,"results"),data(era,"production")
        require(set(receipts)==set(process)=={x["key"] for x in manifest["orders"]},"order mismatch")
        for spec in manifest["orders"]:
            key,sha=spec["key"],spec["sha256"]
            require(digest(read(Path("examples")/era/(key+".json")))==sha,"order digest")
            order=receipts[key]
            require(set(manifest["modes"])==order["arms"].keys(),"missing arm")
            if i in (115,116,119):
                require(sha not in all_orders and order["same_first"],"not a new matched pair")
            if i in (117,118):
                require(sha in all_orders and all_orders[sha]["era"]==("e115" if i==117 else "e114"),
                        "comparison set")
            if i==114:
                prior=data("e113","workshop")["orders"][key]
                require(prior["signatures"][0]["initial"]==order["signatures"][0]["initial"],
                        "changed initial request")
            pair=all_orders.setdefault(sha,dict(era=era,key=key,arms={}))
            for mode,sig in zip(manifest["modes"],order["signatures"],strict=True):
                require(sig["order"]==sha and observed.setdefault(sha,sig["initial"])==sig["initial"],
                        "initial call differs")
                run=order["arms"][mode]
                r=grades["arms"][mode][key]
                detail=process[key][mode]
                require(mode not in pair["arms"] and run["initial"]==pair.setdefault("initial",run["initial"]),
                        "duplicate arm or disagreement")
                require(detail["first"]==sig["initial"] and detail["delivered"]==run["shipped"]==
                        bool(r["file"]),"delivery accounting")
                drafts=[r["grades"]["trial"+str(index)]
                        for index in range(1,1+len(detail["draft_pass"]))]
                require([d["passed"] for d in drafts]==detail["draft_pass"] and
                        bool(run["qualified"])==any(detail["draft_pass"]),"draft accounting")
                for draft in drafts:
                    ident=(sha,draft["product"])
                    require(unique.setdefault(ident,draft["passed"])==draft["passed"],
                            "conflicting grades")
                sent=[row["created"] for row in detail["applications"]
                      if row["transfer"] and "created" in row]
                if i in (115,117) and mode in ("reinvest","pivot"):
                    matched=diag["comparisons"].get(key,{}).get(mode)
                    if matched:
                        slot=matched["step"]
                        require(matched["measured"]==drafts[slot-1]["product"],"matched product")
                        if mode=="pivot":
                            sent.append(slot)
                    require((sent[0] if sent else None)==(matched["step"] if matched else None),
                            "missing matched comparison")
                sample=Counter(runs=1,drafts=len(drafts),passed_drafts=sum(detail["draft_pass"]),
                               available=int(bool(run["qualified"])),
                               delivered=int(run["shipped"]),initial=int(run["initial"] is True),
                               regression=int(bool(run["initial"]) and not run["shipped"]),
                               missed=int(bool(run["qualified"]) and not run["shipped"]),
                               wall_ns=r["elapsed_ns"],exam_ns=r["exam_ns"])
                sample.update({k:r["usage"][k] for k in ("calls","tools","input_tokens",
                               "output_tokens","intervention","inference_ns","test_ns")})
                totals.update(sample)
                if pair["era"]!="e114":
                    by_arm[mode].update(sample)
                pair["arms"][mode]=dict(shipped=run["shipped"],qualified=run["qualified"],
                     measurement_to_draft=sent if mode!="openlab" else None,
                     selected=run.get("selected"),calls=run["calls"],tokens=run["total_tokens"])
    for mode in ("reinvest","pivot","varylab"):
        c=Counter()
        for row in all_orders.values():
            if row["era"]=="e114" or mode not in row["arms"]:
                continue
            a,b=[row["arms"][m]["shipped"] for m in ("openlab",mode)]
            first=row["initial"] is True
            c.update(orders=1,first=int(first),free=int(a),tested=int(b),
                     both=int(a and b),lost=int(a and not b),added=int(b and not a),
                     rescued=int(b and not a and not first))
        cohorts[mode]=dict(c)
    totals.update(distinct_products=len(unique),distinct_passed=sum(unique.values()))
    samples=diag["samples"]
    diagnostic=Counter()
    for d in samples.values():
        diagnostic.update(calls=1,input=d["input"],output=d["output"],wall_ns=d["wall_ns"])
    return dict(production=totals,orders=all_orders,paired_vs_openlab=cohorts,
                new_orders_by_arm=by_arm,diagnostic=diagnostic)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
