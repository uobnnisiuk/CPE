"""Known jobs only. Re-exercise recorded calls, then compare sealed proposals independently."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import version, decode, digest, encode, read, require
from cpe.studio import runtime, pool, salvage
from study_preservation229 import replay, describe, assess, receipts, sha


def population():
    inventory = decode(read(Path("records/e231/visibility.json")))["rows"]
    yield from sorted(k for k in inventory if "/baseunit" in k)
    for b in "ab":
        yield f"e232/baseunit{b}/q1"


def comparison():
    totals = {k:Counter() for k in ("legacy","reclaim")}
    rows, texts = {}, {}
    for name in population():
        era,mode,key = name.split("/")
        root = Path("records")/era
        meta = decode(read(root/"results.json"))
        require(digest(read(root/(mode+".zip")))==meta["archives"][mode],"archive drift")
        grade = meta["arms"][mode][key]
        delivered = grade["file"] is not None
        order,old,calls = receipts(root,mode,key)
        with ZipFile(root/(mode+".zip")) as z:
            raw = z.read(key+"/input.json")
            obj = decode(z.read(key+"/runs/job/objective.json"))
        require(old and calls and all(c["state"]=="ok" for c in calls)
                and sha(old["current"])==grade["grades"]["current"]["product"],"incomplete source")
        if delivered:
            require(read(root/"products"/mode/key/"runs/dispatch"/grade["file"])==
                    old["current"].encode(),"original dispatch drift")
        for style,counts in totals.items():
            target = "base"+style+mode[-1]
            label = f"{era}/{target}/{key}"
            require(obj["mode"]==mode and obj["limits"]==runtime.allocation(target)
                    and obj["installation"]==runtime.adapter(target).profile
                    and obj["seed"]==runtime.OPERATING[target][2],"different budget or equipment")
            book,row = replay(raw,target,calls)
            normal,extras = [],[]
            for d in book["attempts"]:
                route = d["plan"]["route"]
                if route not in ("reclaim","reuse"):
                    normal.append(d)
                    continue
                nodes = book["trial_graph"]["nodes"]
                plan, = [n["value"] for n in nodes.values() if n["kind"]==route and
                         n["value"]["product"]==version(d["text"])]
                extras.append(dict(plan,route=route,step=d["number"],slot=d["calls"],
                               selected=d["selected"]==d["number"],observed=salvage.observed(d),
                               complete=sorted(pool.complete(d)),passed=d["trace"]["passed"]))
            prior = [d for d in old["attempts"] if d["calls"]<=len(row["matched"])]
            require(all(all(d[k]==p[k] for k in ("text","calls","plan","screen")) for d,p in
                        zip(normal,prior,strict=True)),"changed ordinary trial")
            same = old["current"]==book["current"]
            row.update(original=describe(old),retained=describe(book),old_delivered=delivered,
                       old_costs={k:grade["usage"][k] for k in row["costs"]},extras=extras)
            counts.update(runs=1,delivered_before=int(delivered),preserved=int(same and delivered),
                          matched=len(row["matched"]),omitted=row["omitted"],changed=int(not same),
                          tools_delta=row["costs"]["tools"]-row["old_costs"]["tools"],
                          review=int(row["status"]=="Review"))
            for extra in extras:
                counts[extra["route"]]+=1
                counts["selected_"+extra["route"]]+=int(extra["selected"])
            rows[label] = row
            if not same or extras:
                texts[label] = (order,[old["current"],book["current"],
                                        *[book["attempts"][d["step"]-1]["text"] for d in extras]])
    return dict(totals=totals,rows=rows),texts


if __name__=="__main__":
    report,sources = comparison()
    if sys.argv[1:]:
        frozen,exams = map(Path,sys.argv[1:])
        require(read(frozen)==encode(report),"changed public record")
        report = assess(sources,exams)
    sys.stdout.buffer.write(encode(report))
