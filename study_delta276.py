"""Post-seal diagnosis only. Count gains and losses without publishing exam identities."""
from pathlib import Path
import sys
from cpe.plant import decode, digest, encode, read, require
from cpe.studio import salvage
from studio_evidence import snapshot
from study_location263 import fingerprint
from study_movement153 import outcomes
from study_outcome import receipts
from study_start276 import ARMS, BASE, KNOWN


def delta(private,era_id='e276'):
    from study_start276 import CONTRASTS,VIEWS
    require(era_id in ('e276','e278','e280'),'unknown study')
    subjects,arms = (CONTRASTS,VIEWS) if era_id=='e278' else (KNOWN,ARMS)
    jobs = [(n,n,k,BASE,arms) for n,k in subjects.items()]
    if era_id=="e280":
        from study_start280 import schedule
        jobs = [(tag,path.name,key,mode,modes) for tag,path,key,mode,modes in schedule()]
    report = {}
    for tag,era,key,reference,arms in jobs:
        root = Path("records",era)
        data = decode(read(root/"results.json"))
        raw = read(Path("examples",era,key+".json"))
        order = decode(raw)
        tests = decode(snapshot(private/era/"exam",data["criteria"])[key+".exam.json"])
        cache = {}
        universe = set()
        old = 0

        def grade(d):
            if not salvage.observed(d):
                return None
            source = d["text"]
            if source not in cache:
                cache[source] = outcomes(order,source,tests)
            return cache[source]

        for mode in data["arms"]:
            require(digest(read(root/(mode+".zip")))==data["archives"][mode],"older archive")
            o,b,c = receipts(root,mode,key)
            require(o==order,"G1")
            if b:
                for d in b["attempts"]:
                    hits = grade(d)
                    if hits is not None:
                        universe.update(hits)
                        old += 1
        _,base,_ = receipts(root,reference,key)
        incumbent = grade(base["attempts"][base["attempts"][-1]["selected"]-1])
        record = report[tag] = dict(historical_observed=old,covered=len(universe),
                                    distinct_checks=len(cache),paths={})
        for mode in arms:
            o,book,calls = receipts(Path("records",era_id,tag,mode),mode,key)
            require(o==order,"different task")
            obs = []
            for d in book["attempts"]:
                hits = grade(d)
                row = None
                if hits is not None:
                    row = dict(total=len(hits),outside=len(hits-universe))
                    if incumbent is not None:
                        row.update(gained=len(hits-incumbent),lost=len(incumbent-hits))
                obs.append(row)
            record["paths"][mode] = dict(observations=obs,selected=book["attempts"][-1]["selected"])
            if mode=="basewholedutya" and "basealonea" in data["arms"]:
                _,_,direct = receipts(root,"basealonea",key)
                if len(direct)>=3:
                    a,b = direct[2],calls[2]
                    record["against_independent_third"] = dict(
                        same_request=all(a[k]==b[k] for k in ("device","maximum","message","seed")),
                        same_response=fingerprint(a)==fingerprint(b))
        record["checks_including_new"] = len(cache)
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(delta(Path(sys.argv[1]),*sys.argv[2:])))
