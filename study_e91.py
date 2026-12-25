"""Match the decision boundary without consulting grades during production."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from study_reach import report


def boundary(base,mode):
    with ZipFile(base/(mode+".zip")) as archive:
        events = map(decode, archive.read("writing/runs/job/events.jsonl").splitlines())
        calls = [e["details"] for e in events if e["event"]=="Inference"]
        g3 = decode(archive.read("writing/runs/job/g3.json"))["material"]
    book = g3["attempts"]
    require(len(book)>1 and [c["node"] for c in calls[:2]]==["draft","outline"],"missing prefix")
    fork = version([{k:c[k] for k in ("node","message","device","seed","response","maximum")}
                    for c in calls[:2]])
    second = book[1]
    details = second["development"]
    jobs = details["finding"]["questions"]
    paid = calls[book[0]["calls"]:second["calls"]]
    shared = [c for c in paid if c["node"]=="connect"]
    work = [c for c in paid if c["node"]=="address"]
    require(len(work)==len(jobs) and len(shared)<=int(mode=="relate"),"wrong inquiry")
    premise = details["finding"].get("dependency")
    if premise:
        proposal = g3["trial_graph"]["nodes"][premise]["value"]
        require(len(shared)==1 and all(proposal["implication"] in call["message"]["text"]
                                      for call in work),"condition not presented")
    return dict(prefix=fork,questions=jobs, extra_calls=len(shared),dependency=premise,
                address_seeds=[c["seed"] for c in work],formed=len(details["slots"]),
                second_public=second["screen"]["verdict"],selected_after_second=second["selected"],
                final_selection=book[-1]["selected"])


def result():
    base = Path("records/e91")
    data = report(include_e91=True)
    require(data["all_runs"]["e91"]["writing"]["outline"]["order"]==
            decode(Path("examples/e91/calibration.json").read_bytes())["source"],"uncalibrated order")
    a,b = [boundary(base,m) for m in ("outline","relate")]
    require(a["prefix"]==b["prefix"] and a["questions"]==b["questions"],"different starting work")
    return dict(boundary=dict(outline=a, relate=b),**data)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(result()))
