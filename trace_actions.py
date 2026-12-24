"""Compare opening work and inspect method changes after independent acceptance."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from study_freedom import summarize


def read_run(era, arm, key):
    root = Path("records",era)
    row = summarize(root)["orders"][key][arm]
    with ZipFile(root/(arm+".zip")) as z:
        order = decode(z.read(key+"/input.json"))
        material = decode(z.read(key+"/runs/job/g3.json"))["material"]
        events = list(map(decode,z.read(key+"/runs/job/events.jsonl").splitlines()))
        calls = [e["details"] for e in events if e["event"]=="Inference"]
        tools = [e["details"] for e in events if e["event"]=="Tool"]
        objective = decode(z.read(key+"/runs/job/objective.json"))
    trace = [version([c.get(k) for k in ("message","maximum","seed","response")]) for c in calls]
    scale = version([objective["installation"], objective["limits"], order, objective["seed"]])
    for k,v in row["used"].items():
        require(v<=row["limits"][k], "limit "+k)
    ws = material["workspace"] if material else {}
    changes = [e["details"] for e in events if e["event"]=="Composition"]
    notes = [h["observation"] for h in ws.get("history",[]) if h["operation"]=="reconsider"]
    for note in notes:
        require(any(v["digest"]==note["parent"] and version(v["check"])==note["check"] and
                    v["check"]["verdict"]=="Fail" for v in ws["versions"]), "orphan diagnosis")
        require(any(c["parent"]==note["parent"] and c["attempt"]==note["attempt"]
                    for c in changes), "unapproved recast")
        original = {"request":order["request"], **order["files"]}
        require(all(version(original[k])==d for k,d in note["sources"].items()),"stale requirement")
    versions = [v["digest"] for v in ws.get("versions",[])]
    data = dict(first=versions[0] if versions else None, versions=len(versions), distinct=len(set(versions)),
                terminal=row["terminal"], final=row["current"], delivered=row["delivered"],
                strategy_changes=len(changes),designed=sum(n["proposal"] is not None for n in notes),
                truncated=row["capped"], perturbations=[])
    for t in tools:
        if t["device"]=="perturb/1":
            r = t["result"]
            data["perturbations"].append(r)
    revoked = ws.get("withdrawn",{})
    for name,reason in revoked.items():
        require(reason["parent"]==ws["observations"][name]["ref"] and
                any(version(r)==reason["observation"] and r["status"]=="unchanged" and
                    r["parent"]==reason["parent"] for r in data["perturbations"]), "revocation")
    for link in ws.get("bindings",{}).values():
        require(link["measurement"] not in revoked, "reused withdrawn observation")
    data["withdrawn"] = sorted(revoked)
    data["reopened"] = sum(e["event"]=="Reopen measurement" for e in events)
    return scale,trace,data


def compare(old,new):
    a,p,x = read_run(*old)
    b,q,y = read_run(*new)
    require(a==b,"different inputs, seed, equipment or limits")
    prefix = 0
    for i,j in zip(p,q):
        if i!=j:
            break
        prefix += 1
    return dict(control=old, trial=new, matched_calls=prefix, before=x, after=y)


if __name__=="__main__":
    trials = {
        "e67":[(("e65","bridge","patch"),("e67","redirect","patch")),
               (("e67x","bridge","repair"),("e67x","redirect","repair"))],
        "e69":[(("e67x","redirect","repair"),("e69","mirror","repair")),
               (("e69x","redirect","change"),("e69x","mirror","change"))],
        "e68":[(("e66","prior","plan"),("e68","stress","plan")),
               (("e68x","prior","decision"),("e68x","stress","decision"))]
    }
    sys.stdout.buffer.write(encode({k:compare(*pair) for k,pair in
                                zip(("known","fresh"),trials[sys.argv[1]],strict=True)}))
