"""Offline equipment replay. No grader or prompt feedback into production."""
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from cpe.studio import bench, differential, preserve
from trace_actions import compare


def load(era, arm, key):
    with ZipFile(f"records/{era}/{arm}.zip") as z:
        return (decode(z.read(key+"/input.json")),
                decode(z.read(key+"/runs/job/g3.json"))["material"])


def replay():
    rows = []
    for era,key,arms in [("e65","patch",["wide","bridge"]),("e67","patch",["redirect"]),
                         ("e67x","repair",["bridge","redirect"]),("e69","repair",["mirror"]),
                         ("e69x","change",["redirect","mirror"])]:
        for arm in arms:
            order,work = load(era,arm,key)
            for entry in work["workspace"]["history"]:
                if entry["operation"]=="draft":
                    break
                if entry["operation"] not in ("test","experiment"):
                    continue
                plan = entry["detail"]
                report = bench.observe(order,plan)
                require(report["status"]=="measured", "no observation")
                rows.append(dict(era=era,arm=arm,key=key,proposal=version(plan),
                                 before=entry["observation"]["status"], after=report))
    require(len(rows)==13,"action count")
    return rows


def verify(era,arm,key):
    order,material = load(era,arm,key)
    evidence = {}
    if not material:
        return evidence
    for step in material["workspace"]["history"]:
        if step["operation"]=="reproduce":
            report = bench.observe(order,step["detail"])
            require(encode(report)==encode(step["observation"]),"unreproducible incident")
            evidence["incident"] = report
    trace = material.get("reasoning",{})
    evidence["outcome"] = trace.get("outcome")
    if "attempt" in trace:
        old = order["files"]["module.py"]
        before, after = trace["before"], trace["attempt"]
        proposal = trace["graph"]["nodes"][trace["judgment"]]["value"]
        edit = bench.options(old,before)[proposal["patch"]]
        require(edit["source"]==after,"unexpected transplant")
        diff = differential.contrast(order,before,old,preserve.probes(order))
        test = bench.retry(order,after,diff,proposal["difference"])
        require(encode(test)==encode(trace["check"]), "inconsistent repair")
        require(material["current"]==(after if test["verdict"]=="Pass" else before),"promotion")
        evidence.update(test=test, edit=proposal)
    return evidence


if __name__=="__main__":
    known = ("e70","splice","repair")
    fresh = ("e70x","loom","feature")
    sys.stdout.buffer.write(encode(dict(
        replay=replay(),known=compare(("e69","mirror","repair"),known),
        fresh=compare(("e70x","mirror","feature"),fresh),
        splice=verify(*known),loom=verify(*fresh))))
