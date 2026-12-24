"""Reconcile the public diagnostic, actual equipment trace, new context and external outcome."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from cpe.studio import activity
from cpe.studio.lineage import Lineage
from study_e77 import measure
from study_freedom import summarize


def inspect(root, mode, key, seen):
    data = summarize(root)["orders"][key][mode]
    scores = decode((root/"results.json").read_bytes())
    grades = scores["arms"][mode][key]["grades"]
    with ZipFile(root/(mode+".zip")) as z:
        row = measure(z,key,mode,data,grades,seen)
        doc = decode(z.read(key+"/input.json"))
        job = key+"/runs/job/"
        work = decode(z.read(job+"g3.json"))["material"]
        events = list(map(decode,z.read(job+"events.jsonl").splitlines()))
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    row.update(cohort=root.name,order=version(doc),criteria=scores["criteria"][key+".exam.json"],
               calls=[version([c.get(f) for f in ("message","seed","maximum","response")]) for c in calls],
               screens=[], switched=False, measured=False, counts_in_prompt=False)
    if not work:
        return row
    book = work["attempts"]
    row["screens"] = [version(t["screen"]) for t in book]
    row["eligible"] = activity.stalled(book[:2])
    nodes = Lineage(**work["trial_graph"])
    traces = [(k,n) for k,n in nodes.nodes.items() if n["kind"]=="activity"]
    require(len(traces)==int(mode=="isolate" and row["eligible"]), "unexplained switch")
    if traces:
        ref, trace = traces[0]
        report = trace["value"]
        context = nodes.get(nodes.get(book[2]["candidate"])["parents"][0])
        require(ref in context["parents"] and trace["parents"][-1]==book[1]["candidate"]
                and report["original"]==version(book[1]["text"])
                and activity.handoff(report)==context["value"]["prior"]
                and sum(e["event"]=="Tool" and e["details"]["result"]==report for e in events)==1,
                "unbound activity")
        require(not row["trials"][2]["prior_to_plan"] and not row["trials"][2]["prior_to_draft"],
                "full prior in intervention")
        new_design, = [c for c in calls[book[1]["calls"]:book[2]["calls"]]
                       if c["node"]=="design" and c["state"]=="ok"]
        measured = report["status"]=="observed"
        included = activity.handoff(report) in new_design["message"]["text"]
        require(included, "lost observation")
        row.update(switched=True, measured=measured, counts_in_prompt=measured and included, activity=report,
                   public_recovery=book[2]["screen"]["verdict"]=="Pass")
    return row


def compare(key):
    known = key=="code"
    seen, runs = {}, {}
    for mode in ("resample","accumulate","isolate"):
        cohort = ("e78" if mode=="isolate" else "e77") if known else "e78x"
        runs[mode] = inspect(Path("records",cohort),mode,key,seen)
    exp, ctrl = runs["isolate"],runs["accumulate"]
    for k in ("order","criteria"):
        require(len({r[k] for r in runs.values()})==1,"unmatched order or criteria")
    return dict(runs=runs, common_first=len({tuple(r["calls"][:1]) for r in runs.values()})==1
                and all(r["calls"] for r in runs.values()),
                matched_before_switch=bool(exp["switched"] and len(exp["calls"])>=3
                    and exp["calls"][:3]==ctrl["calls"][:3]
                    and exp["screens"][:2]==ctrl["screens"][:2]),
                identical_run=exp["calls"]==ctrl["calls"] and exp["screens"]==ctrl["screens"],
                vs_resample=int(exp["delivered"])-int(runs["resample"]["delivered"]),
                gain=exp["delivered"] and not ctrl["delivered"],
                loss=ctrl["delivered"] and not exp["delivered"])


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(development=compare("code"),transfer=compare("transfer"))))
