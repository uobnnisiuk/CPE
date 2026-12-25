"""Post-production. Check common inputs through the first opportunity to reuse real work."""
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import decode, encode, require, version
from cpe.studio import amend
from cpe.studio.work import content
from study_frontier import compare
from study_freedom import summarize


def trace(root, mode, key):
    with ZipFile(root/(mode+".zip")) as z:
        order = decode(z.read(key+"/input.json"))
        job = key+"/runs/job/"
        work = decode(z.read(job+"g3.json"))["material"]
        events = [decode(x) for x in z.read(job+"events.jsonl").splitlines()]
    observations = []
    for e in events:
        d = e["details"]
        if e["event"]=="Inference":
            observations.append(("model",d["node"],version({k:d.get(k) for k in
                ("node","seed","device","message","maximum","response")})))
        elif e["event"]=="Tool":
            observations.append(("tool",d["device"],version([d["inputs"],d["result"]])))
    mixed = []
    if not work:
        return observations,mixed
    book = work["attempts"]
    grades = decode((root/"results.json").read_bytes())["arms"][mode][key]["grades"]
    for j,r in enumerate(book):
        d = r.get("development",{})
        f = d.get("finding",{})
        if not f.get("fragment"):
            continue
        base = book[book[j-1]["selected"]-1]
        g = work["trial_graph"]["nodes"]
        candidate = g[d["assembly"]]
        part = g[f["fragment"]]
        require(part["parents"]==[candidate["parents"][0],d["origin"]]
                and part["kind"]=="fragment", "wrong inquiry")
        seq = f.get("sequence",[])
        if seq:
            require(f["base"]==base["candidate"] and
                    candidate["parents"][-2:]==[f["fragment"],f["base"]],"detached work")
            units = {"p"+str(i):s for i,s in enumerate(amend.units(order,base["text"]),1)}
            parts = part["value"]
            units.update({k:x["text"] for k,x in parts.items()})
            raw = "\n".join(units[k] for k in seq)
            refs = [i for k in seq if k in parts for i in parts[k]["refs"]]
            require(r["text"]==content(raw,order) and d["refs"]==refs,"changed assembly")
        mixed.append(dict(trial=j+1,base=base["number"],fragments=len(part["value"]),installed=bool(seq),
                          kept=sum(k.startswith("p") for k in seq),added=sum(k.startswith("n") for k in seq),
                          references=d["refs"] if seq else [],differs=base["text"]!=r["text"],
                          promoted=r["selected"]==r["number"],
                          base_pass=grades["trial"+str(base["number"])]["passed"],
                          candidate_pass=grades["trial"+str(j+1)]["passed"]))
    return observations,mixed


def study(root):
    result = {}
    for key in summarize(root)["orders"]:
        pair = compare((root,"frontier",key),(root,"amend",key))
        control,_ = trace(root,"frontier",key)
        change,steps = trace(root,"amend",key)
        joint = 0
        for a,b in zip(control,change):
            if a!=b:
                break
            joint+=1
        first = next((i for i,t in enumerate(change) if t[0:2]==("model","resolve")),None)
        pair.update(shared_actions=joint,shared_observations=sum(t[0]=="tool" for t in change[:joint]),
                    matched_before_edit=bool(first is not None and first==joint),integration=steps)
        result[key] = pair
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e89"))))
