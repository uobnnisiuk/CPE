"""Offline coverage of whole-API transfers. No ranking, filtering by grade or release."""
from itertools import combinations
from pathlib import Path
import sys

from cpe.plant import Halt, decode, encode, read, require, version
from cpe.studio import interventions, salvage
from cpe.studio.work import content
from study_relations205 import ORDERS, material, passes, screen


def candidates(order, x, y):
    names = {a["name"] for a in order["api"]}
    require(len(names)==2,"expected two APIs")
    originals = {content("\n".join(d["units"][k] for k in sorted(d["units"])),order)
                 for d in (x,y)}
    for recipient,donor in ((x,y),(y,x)):
        for k in sorted(names):
            take = salvage.closure(donor,[k])
            for group in ([{k},take] if len(take)>1 else [{k}]):
                try:
                    code = content(interventions.transfer(order,recipient,donor,group),order)
                except Halt as exc:
                    if str(exc)!="unusable draft":
                        raise
                    code = None
                if code not in originals:
                    yield recipient,donor,k,sorted(group),code


def jobs(group):
    require(group in ("known","new","e206"),"population")
    for era,n in {"known":ORDERS,"new":{205:3},"e206":{206:2}}[group].items():
        for i in range(1,n+1):
            yield era,f"q{i}"


def collect(group,live=None):
    report = {}
    for era,key in jobs(group):
        books = dict(a=[],b=[])
        for suffix in books:
            order,books[suffix] = material(era,key,suffix,live)
        def tag(d):
            return d["origins"][0]+str(d["number"])
        drafts = [d for book in books.values() for d in book]
        products = {version(d["text"]):d["text"] for d in drafts}
        parents = {tag(d):version(d["text"]) for d in drafts
                   if d["screen"]["verdict"]!="Pass" and salvage.observed(d)}
        trials,checks = [],{}
        for x,y in combinations([d for d in drafts if tag(d) in parents],2):
            paths = []
            for a,b,k,units,code in candidates(order,x,y):
                digest = version(code) if code is not None else None
                paths.append(dict(base=tag(a),donor=tag(b),api=k,take=units,output=digest))
                if code is not None and digest not in checks:
                    products[digest] = code
                    d = screen(order,code,0)
                    checks[digest] = dict(public=d["screen"]["verdict"],
                                          passed=sorted(passes(d)),observed=salvage.observed(d))
            trials.append(dict(pair=[tag(x),tag(y)],same=passes(x)==passes(y),
                               cross=x["origins"]!=y["origins"],paths=paths))
        report[f"e{era}/{key}"] = dict(counts={s:len(b) for s,b in books.items()},
            order=version(order),parents=parents,checks=checks,trials=trials,products=products)
    return report


def assess(group,path,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot,criteria
    plans = decode(read(path))
    require(plans==collect(group),"transfer drift")
    results,banks = {},{}
    for era,key in jobs(group):
        label = f"e{era}/{key}"
        plan = plans[label]
        root = Path(f"examples/e{era}")
        if era not in banks:
            orders = {k:read(root/(k+".json")) for e,k in jobs(group) if e==era}
            banks[era] = snapshot(private/f"e{era}/exam",criteria(root,orders))
        order = decode(read(root/(key+".json")))
        require(version(order)==plan["order"],"order drift")
        tests = decode(banks[era][key+".exam.json"])
        def hits(code):
            seen = outcomes(order,code,tests)
            return None if seen is None else len(seen)
        results[label] = dict(total=sum(map(len,tests.values())),hits={
            k:hits(plan["products"][k]) for k in sorted(set(plan["parents"].values())|set(plan["checks"]))})
    return results


if __name__=="__main__":
    group,*args = sys.argv[1:]
    if len(args)==2:
        rows = assess(group,*map(Path,args))
    else:
        require(not args or len(args)==1 and group in ("new","e206"),"unexpected source")
        rows = collect(group,Path(args[0]) if args else None)
    sys.stdout.buffer.write(encode(rows))
