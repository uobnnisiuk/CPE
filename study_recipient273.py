"""Post-seal only. Hold the realized local request and response fixed."""
from collections import Counter
from pathlib import Path
import sys
from cpe.plant import decode,digest,encode,read,require
from cpe.studio import branching,construct,instruments,salvage
from cpe.studio.work import content
from cpe.studio.workshop import combine
from study_location263 import fingerprint
from study_omit266 import score
from study_outcome import receipts


def panel():
    totals = Counter()
    rows = []
    for n in range(234,272):
        root = Path(f"records/e{n}")
        if not (root/"results.json").is_file():
            continue
        totals["eras"] += 1
        data = decode(read(root/"results.json"))
        for m,orders in data["arms"].items():
            if not m.startswith("base"):
                continue
            require(digest(read(root/(m+".zip")))==data["archives"][m],"archive")
            for k in orders:
                o,g,c = receipts(root,m,k)
                if len(o.get("api",[]))!=2:
                    continue
                totals["runs"] += 1
                for d in g["attempts"] if g else []:
                    if (d["plan"]["route"]!="reclaim" or d["selected"]==d["number"]
                            or not salvage.observed(d)):
                        continue
                    bad = {t["name"] for t in d["trace"]["conditions"] if t["result"]!="passed"}
                    if len(bad)!=1:
                        continue
                    j = d["calls"]
                    action = "none" if j==len(c) else "local" if c[j]["message"].get("start") else "whole"
                    totals[action] += 1
                    rows.append(dict(era=n,key=k,mode=m,material=d["number"],action=action))
    return dict(counts=totals,opportunities=rows)


def contrast(private):
    group = panel()
    job, = [x for x in group["opportunities"] if x["action"]=="local"]
    n,k,m = job["era"],job["key"],job["mode"]
    root = Path(f"records/e{n}")
    o,g,c = receipts(root,m,k)
    h = g["attempts"]
    w = h[job["material"]-1]
    active = h[w["selected"]-1]
    j = w["calls"]
    call = c[j]
    a,_,keep = construct.frontier(o,w)
    other,_,peers = construct.frontier(o,active)
    require(keep and a==other and keep==peers and w["trace"]["passed"]==active["trace"]["passed"],
            "not the same work")
    msg = branching.instructions(o,plan=dict(route="local",target=a))
    msg["start"] = "def "+a+"(xs):\n"
    msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
    require(call["node"]=="retry" and call["message"]==msg and call["maximum"]==1600 and
            call["state"]=="ok","changed commission")
    reply = call["response"]["text"]
    head = msg["start"]
    piece = content(reply if reply.lstrip().startswith(head.rstrip()) else head+reply,o)

    def link(d):
        # Canonical JSON sorts dictionary keys. Restore file order by measured source spans.
        units = branching.files(d["text"],d["trace"]["calls"])
        require(units==d["units"],"different source")
        return content(combine(dict(units=units),a,piece),o)

    original = h[w["number"]]
    require(original["base"]==active["number"] and original["calls"]==j+1
            and link(active)==original["text"] and not original["units"],"control drift")
    src = link(w)
    # Only the newly assembled version goes to the standard isolated check.
    check = instruments.incident(o,src)
    trace = branching.trace(o,check)
    parts = branching.files(src,trace["calls"])
    retained = [s for s in keep if w["units"][s]==parts.get(s)]
    if private:
        from studio_evidence import snapshot
        bank = snapshot(private/root.name/"exam",decode(read(root/"results.json"))["criteria"])
        tests = decode(bank[k+".exam.json"])
        drafts = [active,w,dict(text=src,trace=trace,units=parts,selected=3)]
        return dict(zip(("incumbent","material","linked"),
                        score(o,dict(attempts=drafts),tests)["trials"],strict=True))
    return dict(group,job=job,old=active["candidate"],work=w["candidate"],
                next_call=fingerprint(call),seed=call["seed"],target=a,retained=retained,
                original=original["screen"],before=w["trace"]["passed"],
                product=src,public=check,passed=trace["passed"])


if __name__=="__main__":
    sys.stdout.buffer.write(encode(contrast(Path(sys.argv[1]) if sys.argv[1:] else None)))
