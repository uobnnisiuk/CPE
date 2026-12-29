"""Report same-history effects separately for each population, without private inputs."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require


def summarize(plans,scores):
    groups = {name:Counter() for name in ("chain","split","early","switch")}
    diff = []
    unavailable = []
    require(plans.keys()==scores.keys(),"coverage drift")
    for key,d in plans.items():
        if not d:
            unavailable.append(key)
            require(scores[key] is None,"graded missing draft")
            continue
        counts = scores[key]["hits"]
        total = scores[key]["total"]
        for suffix,row in d["rows"].items():
            def hit(x):
                return counts[x["source"]]
            item = dict(order=key,seed=suffix)
            for name in ("chain","split"):
                plan = row[name]
                group = groups[name]
                a,b = hit(plan["start"]),hit(plan["final"])
                require(plan["calls"]<=5 and len(plan["checks"])<=3,"unexpected allowance")
                group.update(dict(pairs=1,calls=plan["calls"],checks=len(plan["checks"]),
                    generated=int(bool(plan["checks"])),public=int(plan["met"]),
                    before=int(a==total),after=int(b==total),gained=int(a!=total and b==total),
                    lost=int(a==total and b!=total),changed=int(plan["start"]!=plan["final"])))
                steps = []
                for check in plan["checks"]:
                    kind = check["plan"]["edit"]["kind"]
                    cross = len(check["outcome"]["origins"])>1
                    group["mixed"] += int(cross)
                    group["kept_mixed"] += int(cross and check["kept"])
                    group[kind] += 1
                    steps.append(dict(kind=kind,cross_seed=cross,kept=check["kept"],
                                      inputs=list(map(hit,check["inputs"])),
                                      output=hit(check["outcome"])))
                item[name] = dict(before=a,after=b,steps=steps)
            group = groups["switch"]
            for stage in ("before","after"):
                x,y = (item[n][stage]==total for n in ("chain","split"))
                group[stage+"_split_only"] += int(y and not x)
                group[stage+"_chain_only"] += int(x and not y)
            early = row["early"]
            cost = sum(len(p["checks"]) for p in early)
            groups["early"]["checks"] += cost
            if early and early[-1]["met"]:
                stop = early[-1]
                potential = row["chain"]["calls"]-stop["calls"]
                good = hit(stop["final"])==total
                groups["early"].update(dict(earlier=1,independent=int(good),
                                             remaining_calls=potential))
                item["early"] = dict(stop=stop["calls"],remaining=potential,
                                    held=hit(stop["final"]),checks=cost)
            diff.append(item)
    return dict(groups=groups,rows=diff,unavailable=unavailable)


def support(plans,scores):
    """Count distinct products per order. Pair counts include repeated drafts."""
    rows,totals = {},Counter()
    require(plans.keys()==scores.keys(),"incomplete population")
    for k,p in plans.items():
        grade = scores[k]
        hits = grade["hits"]
        n = grade["total"]
        checks = p["checks"]
        original = set(p["parents"].values())
        require(hits.keys()==checks.keys()|original,"transfer scope drift")
        counts = Counter(orders=1,trials=sum(p["counts"].values()),parents=len(p["parents"]),
            pairs=len(p["trials"]),checks=len(checks),rejected=sum(not c["observed"] for c in checks.values()),
            public=sum(c["public"]=="Pass" for c in checks.values()),
            independent=sum(hits[t]==n for t in checks),unknown=sum(hits[t] is None for t in checks),
            prior_complete=sum(hits[t]==n for t in original))
        for category in ("within","cross","equal"):
            def include(row):
                return row["same"] if category=="equal" else row["cross"]==(category=="cross")
            group = [row for row in p["trials"] if include(row)]
            made,better,met,complete = set(),set(),set(),set()
            for pair in group:
                x,y = (hits[p["parents"][q]] for q in pair["pair"])
                for link in pair["paths"]:
                    t = link["output"]
                    if t is None:
                        continue
                    made.add(t)
                    if x is not None and y is not None and hits[t] is not None and hits[t]>max(x,y):
                        better.add(t)
                        if hits[t]==n:
                            complete.add(t)
                            if checks[t]["public"]=="Pass":
                                met.add(t)
            part = dict(pairs=len(group),changed=len(made),better=len(better),
                        complete=len(complete),independent_and_public=len(met))
            counts.update({category+"_"+key:value for key,value in part.items()})
        rows[k] = counts
        totals.update(counts)
    return dict(rows=rows,totals=totals)


if __name__=="__main__":
    root = Path(sys.argv[1])
    def load(name):
        return decode(read(root/(name+".json")))
    result = {}
    for label,k,j in (("known","previous","coverage"),("new","relations","ceiling")):
        row = summarize(load(k),load(k+"-score"))
        row["support"] = support(load(j),load(j+"-score"))
        result[label] = row
    sys.stdout.buffer.write(encode(result))
