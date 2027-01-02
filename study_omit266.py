"""Ablate retention, not recovery. Exact transcripts only, never submit for dispatch."""
from contextlib import nullcontext
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import components,pool,runtime,salvage
from cpe.studio.lineage import Lineage
from study_preservation229 import describe,receipts,replay
from study_workshop import ordered
from study_location263 import fingerprint


def recount(book):
    d = book["attempts"]
    actions = [dict(kind=n["kind"],value=n["value"]) for n in ordered(Lineage(**book["trial_graph"]))
               if n["kind"] in ("duty-carry","opportunity","notice")]
    return dict(actions=actions,product=describe(book),
                attempts=[dict(route=t["plan"]["route"],slot=t["calls"],selected=t["selected"],
                   observed=salvage.observed(t),supported=sorted(pool.complete(t)),
                   refused=t["screen"]["errors"][:1] if not t["units"] else [],
                   public=t["trace"]["passed"]) for t in d])


def score(o,m,tests):
    from study_movement153 import outcomes
    rows = []
    for d in m["attempts"]:
        if not salvage.observed(d):
            rows.append(None)
            continue
        hits = outcomes(o,d["text"],tests)
        if hits is None:
            rows.append(None)
            continue
        total = 0
        cols = {}
        for a in o["api"]:
            end = total+len(tests[a["name"]])
            cols[a["name"]] = sum(total<i<=end for i in hits)
            total = end
        rows.append(cols)
    return dict(trials=rows,final=rows[m["attempts"][-1]["selected"]-1])


def study(private=None):
    new = decode(read(Path("records/e266/repair.json")))
    result = {}
    for n in range(255,266,2):
        era = "e"+str(n)
        root = Path("records")/era
        data = decode(read(root/"results.json"))
        if private:
            from studio_evidence import snapshot
            bank = snapshot(private/era/"exam",data["criteria"])
        for b in "ab":
            old,mode = "basepairwork"+b,"baseremainder"+b
            for key,grade in data["arms"][old].items():
                raw = read(Path("examples",era,key+".json"))
                o,m,calls = receipts(root,old,key)
                path = root/(old+".zip")
                require(decode(raw)==o and digest(read(path))==data["archives"][old],"archive")
                with ZipFile(path) as archive:
                    objective = decode(archive.read(key+"/runs/job/objective.json"))
                require(objective["limits"]==runtime.allocation(mode) and
                        objective["installation"]==runtime.adapter(mode).profile and
                        objective["seed"]==runtime.OPERATING[mode][2],"incompatible station")
                slot = result["/".join((era,key,b))] = {}
                if private:
                    tests = decode(bank[key+".exam.json"])

                def record(label,book,detail):
                    slot[label] = (score(o,book,tests) if private else
                                   dict(recount(book),detail=detail,same=book["current"]==m["current"]))

                original,info = replay(raw,old,calls)
                require(recount(original)==recount(m),"original")
                record("original",m,dict(info,delivered=bool(grade["file"])))
                if not m["attempts"][0]["units"]:
                    with patch.object(components,"carry",return_value={}):
                        obs,info = replay(raw,mode,calls)
                    require(obs["current"]==m["current"] and not info["omitted"],"observation displaced work")
                    record("observe",obs,info)
                source = calls
                if (n,key,b)==(263,"q1","a"):
                    source = new["calls"]
                    require(new["order"]==digest(raw),"replacement order")
                book,info = replay(raw,mode,source)
                if source is not calls:
                    require(version(book)==new["material"],"different live product")
                    info["fresh"] = new["meter"]
                    info["matched_prefix"] = next((j for j,(x,y) in enumerate(zip(calls,source))
                         if fingerprint(x)!=fingerprint(y)),min(len(calls),len(source)))
                record("retain",book,info)
                if (n,key,b)==(265,"q1","b"):
                    a,notice,log = receipts(root,"baseobserveb",key)
                    require(o==a and fingerprint(calls[0])==fingerprint(log[0]),"different first call")
                    recheck,info = replay(raw,"baseobserveb",log)
                    require(recount(recheck)==recount(notice),"notice")
                    record("notice",notice,info)
    require(len(result)==24,"missing history")
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if sys.argv[1:] else None)))
