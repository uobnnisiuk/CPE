"""After per-tag replay. Check that recovery has the same work before the branch."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, require, version
from study_weave import record


def sequence(era,mode):
    root = Path("records",era)
    with ZipFile(root/(mode+".zip")) as z:
        prefix = "writing/runs/job/"
        material = decode(z.read(prefix+"g3.json"))["material"]
        events = [decode(line) for line in z.read(prefix+"events.jsonl").splitlines()]
    calls = []
    for e in events:
        d = e["details"]
        if e["event"]=="Inference":
            calls.append(version({k:d.get(k) for k in ("node","device","message","maximum","seed","response")}))
    grades = decode((root/"results.json").read_bytes())["arms"][mode]["writing"]["grades"]
    return material["attempts"] if material else [],calls,grades


def paired(old, new):
    a,b = record(old,"weave"),record(new,"recover")
    require(all(a[k]==b[k] for k in ("contract","exam","allocation")),"different order")
    before, left, previous = sequence(old,"weave")
    after, right, current = sequence(new,"recover")
    same = bool(before and before==after[:len(before)] and left==right[:len(left)])
    overlap = {r["product"]:r for r in previous.values()}
    repeats = {r["product"]:r==overlap[r["product"]] for r in current.values() if r["product"] in overlap}
    recovered = any(r["decision"]=="restore" for r in b["activity"])
    if recovered:
        require(len(after)>=3 and after[-2]["screen"]["verdict"]=="Fail" and
                after[-1]["tools"]>after[-2]["tools"],"restoration without check")
    last = after[-1] if after else {}
    workset = a["index"]==b["index"]
    paired_branch = bool(recovered and same and workset and len(after)==len(before)+1 and
                         before[-1]["screen"]["verdict"]=="Fail" and
                         len(repeats)==len({v["product"] for v in previous.values()}) and
                         all(repeats.values()))
    selected = bool(recovered and last["selected"]==len(after))
    return dict(control=a,treatment=b,same_prefix=same, matched_grades=repeats,attempted=recovered,
                matched_recovery=paired_branch, restored_selected=selected,
                restored_grade=current["trial"+str(len(after))] if recovered else None,
                rescued=bool(paired_branch and selected and b["delivered"] and not a["delivered"]),
                equal_workset=a["index"]==b["index"],before=[dict(
                    sha=digest(i["text"].encode()),public=i["screen"]["verdict"]) for i in before],
                after=[dict(sha=digest(i["text"].encode()), public=i["screen"]["verdict"]) for i in after])


def costs():
    rows = []
    for epoch in ("e83","e84","e85","e86","e86x","e87","e87x"):
        run = decode(Path("records",epoch,"comparison.json").read_bytes())
        for key,arms in run["orders"].items():
            for mode,arm in arms.items():
                rows.append(dict(epoch=epoch,key=key,mode=mode,delivered=arm["delivered"],
                                 **{k:arm["resources"][k] for k in ("input_tokens","output_tokens",
                                     "wall_ns","cpu_ns","intervention","calls","tools")}))
    return dict(runs=len(rows), totals={k:sum(r[k] for r in rows)
                for k in ("input_tokens","output_tokens","wall_ns","cpu_ns",
                          "intervention","calls","tools")},rows=rows)


if __name__=="__main__":
    known = paired("e86x","e87x")
    unseen = paired("e87","e87")
    require(known["control"]["contract"]!=unseen["control"]["contract"],"order separation")
    sys.stdout.buffer.write(encode(dict(known=known,unseen=unseen,series=costs())))
