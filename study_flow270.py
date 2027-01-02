"""Read the actual G3 edges from each response through assembly to final selection."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_location263 import fingerprint
from study_outcome import receipts
from study_preservation229 import replay
from study_omit266 import recount,score
from study_route270 import ROOT,survey
from study_workshop import ordered


def flow(order,book,calls):
    """Count unchanged source and text, not inferred causality or similar implementations."""
    graph = Lineage(**book["trial_graph"])
    graph.check()
    roles,held,seen = [],{},set()
    reviews = []
    joined = None
    drafts = book["attempts"]
    final = drafts[drafts[-1]["selected"]-1]
    api = {a["name"]:a for a in order["api"]}
    for node in ordered(graph):
        value = node["value"]
        if node["kind"]=="duty-review":
            require(value["action"] in ("whole","assemble"),"unexpected branch")
            reviews.append(value)
        if node["kind"]=="duty-result":
            k,i = value["target"],value["slot"]
            other, = set(api)-{k}
            peer = held.get(other)
            relation = ("complete" if peer["full"] else "observed") if peer else (
                "exhausted" if sum(r["name"]==other for r in roles)>=2 else "available later")
            source = graph.get(value["source"])["value"]
            c = calls[i-1]
            require(c["node"]=="piece" and source==dict(target=k,slot=i,
                source=c["message"]["start"]+c["response"]["text"]),"unbound role")
            before = held[k]["passed"] if k in held else None
            passed = value["passed"]
            take = passed is not None and (before is None or set(passed)>set(before))
            require(take==value["retained"],"retention")
            row = dict(slot=i,name=k,repeat=k in seen,partner=relation,before=before,
                       passed=passed,full=passed is not None and len(passed)==len(api[k]["tests"]),
                       taken=take,held=False,joined=False,identified=False,final=False,ref=version(node))
            seen.add(k)
            roles.append(row)
            if take:
                held[k] = row
        if node["kind"]=="duty-assembly":
            require(joined is None and held.keys()==api.keys(),"missing part")
            joined, = [d for d in drafts if d["plan"]["route"]=="assemble"]
            require(value["parts"]=={k:h["ref"] for k,h in held.items()}
                    and set(value["parts"].values())<=set(node["parents"])
                    and value["product"]==version(joined["text"])
                    and version(node) in graph.get(joined["candidate"])["parents"],"different assembly")
    require(len(roles)==sum(c["node"]=="piece" for c in calls) and
            len(reviews)<=1,"unexpected calls")
    for k,row in held.items():
        row["held"] = True
        if joined:
            row["joined"] = True
            v = graph.get(row["ref"])["value"]
            raw = graph.get(v["source"])["value"]["source"]
            part = content(raw,dict(order,api=[api[k]]))
            row["identified"] = joined["units"].get(k)==part
            row["final"] = (row["identified"] and final["units"].get(k)==part
                            and final["sources"].get(k)==joined["sources"][k])
    return dict(roles=roles,review=reviews[0] if reviews else None,assembly=joined and joined["calls"],
                final=version(book["current"]),routes=[d["plan"] for d in drafts])


def comparison(order,old,first,new,second):
    common = next((i for i,(a,b) in enumerate(zip(first,second)) if fingerprint(a)!=fingerprint(b)),
                  min(len(first),len(second)))
    return dict(common=common,before=flow(order,old,first),after=flow(order,new,second),
                displaced=[c["node"] for c in first[common:]],actual=[c["node"] for c in second[common:]],
                same=old["current"]==new["current"])


def study(private=None):
    panel = survey()
    new = decode(read(ROOT/"live.json"))
    require(new.keys()=={label for label,r in panel.items() if r["change"]},"missing run")
    result = {}
    for label,r in panel.items():
        n,key,b = label.split("-")
        root = Path("records","e"+n)
        raw = read(Path("examples",root.name,key+".json"))
        order,old,calls = receipts(root,r["original"],key)
        actual = new[label]["calls"] if label in new else calls
        book,info = replay(raw,r["mode"],actual)
        if label in new:
            require(new[label]["material"]==version(book) and not info["omitted"],"drift")
        else:
            require(not info["omitted"] and recount(book)==recount(old),"changed comparison")
        item = comparison(order,old,calls,book,actual)
        expected,observed = r["change"],item["after"]["review"]
        item["matched"] = (bool(expected)==bool(observed) and
            (not expected or (item["common"]==expected["slot"]-1 and
             all(expected[k]==observed[k] for k in expected))))
        item["usage"] = info["costs"]
        item["product"] = recount(book)
        if private:
            from studio_evidence import snapshot
            archive = decode(read(root/"results.json"))
            tests = decode(snapshot(private/root.name/"exam",archive["criteria"])[key+".exam.json"])
            result[label] = dict(before=score(order,old,tests),after=score(order,book,tests))
        else:
            result[label] = item
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if sys.argv[1:] else None)))
