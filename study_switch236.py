"""Known-only dispatch diagnosis. Require exact original seed, message and completion."""
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import construct,contextual
from study_context235 import receipts,describe,replay


def study():
    known = decode(read(Path("records/e235/known.json")))["rows"]
    result,materials = {},{}
    for name,row in known.items():
        arm = row["arms"]["contextual"]
        slot = next((o["after"] for o in arm["opportunities"]
                     if o["decision"]=="no correspondence" and o["after"]<len(arm["matched"])),None)
        if not slot:
            continue
        require(not arm["proposals"],"ambiguous call and proposal index")
        era,mode,key = name.split("/")
        root = Path("records")/era
        other = mode.replace("unit","alone")
        r = result[name] = dict(prefix=slot,matched=False)
        if not (root/(other+".zip")).exists():
            continue
        order,old,local = receipts(root,mode,key)
        same,alt,whole = receipts(root,other,key)
        require(order==same and len(local)==len(whole)==5,"different budget")
        for m in mode,other:
            require(digest(read(root/(m+".zip")))==decode(read(root/"results.json"))["archives"][m],
                    "changed source")
        with ZipFile(root/(mode+".zip")) as z:
            raw = z.read(key+"/input.json")
        timeline = []
        def match(*args):
            why,choice = original(*args)
            timeline.append(why)
            return why,choice
        def supply(*args):
            if any(o["decision"]=="no correspondence" for o in timeline):
                return None
            return frontier(*args)
        original,frontier = contextual.match,construct.frontier
        with patch.object(contextual,"match",match),patch.object(construct,"frontier",supply):
            new,detail = replay(raw,arm["mode"],local[:slot]+whole[slot:])
        history = new["attempts"]
        normal = [d for d in history if d["plan"]["route"]!="transplant"]
        require(len(detail["matched"])>slot and detail["matched"][:slot]==arm["matched"][:slot]
                and len(normal)==len(detail["matched"]) and any(o["decision"]=="no correspondence"
                    for o in timeline) and normal[slot]["text"]==alt["attempts"][slot]["text"]
                and normal[slot]["text"]!=old["attempts"][slot]["text"],"no effective switch")
        for i,d in enumerate(normal):
            require(d["text"]==(old if i<slot else alt)["attempts"][i]["text"],"not recorded")
        r.update(matched=True,decisions=timeline,prior=describe(old),terminal=describe(new),
                 trace=detail,trials=[dict(step=d["number"],product=version(d["text"]),
                     route=d["plan"]["route"],public=d["trace"]["passed"],selected=d["selected"])
                     for d in history])
        materials[name] = order,old,alt,new
    return result,materials


if __name__=="__main__":
    report,materials = study()
    if sys.argv[1:]:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        pin,root = map(Path,sys.argv[1:])
        require(encode(report)==read(pin),"different request history")
        report = {}
        for name,(order,old,alt,new) in materials.items():
            era,_,key = name.split("/")
            pins = decode(read(Path("records")/era/"results.json"))["criteria"]
            cases = decode(snapshot(root/era/"exam",pins)[key+".exam.json"])
            def measure(t):
                hits = outcomes(order,t,cases)
                return len(hits) if hits is not None else None
            report[name] = dict(unit=measure(old["current"]),alone=measure(alt["current"]),
                    retained=measure(new["current"]),trials=[measure(t["text"]) for t in new["attempts"]])
    sys.stdout.buffer.write(encode(report))
