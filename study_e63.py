"""Account for failed as well as completed orders, and verify the actual division of work."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio import desk, obligations
from study_e59_e61 import cohort
from study_e62 import contrast, exposure


def contexts(archive, key, mode):
    prefix = key+"/runs/job/"
    original = decode(archive.read(key+"/input.json"))
    request = original["request"]
    require(original == decode(archive.read(prefix+"g1.json"))["order"], "changed order")
    brief = desk.briefing(original)
    analysis = brief if mode=="lens" else None
    planning = []
    selection = None
    contacts = Counter()
    for event in map(decode, archive.read(prefix+"events.jsonl").splitlines()):
        d = event["details"]
        if event["event"] == "Allocation":
            require(mode=="split" and selection is None and planning, "unexpected allocation")
            selection = obligations.bind(request, planning[-1]["response"]["text"])
            analysis = obligations.focus(brief, request, selection)
            require(selection==d["selection"] and version(analysis)==d["context"], "allocation binding")
            continue
        if event["event"] != "Inference":
            continue
        job = d["node"]
        contacts[job] += 1
        if job=="allocate":
            require(mode=="split" and selection is None and d["message"]==obligations.ask(request),
                    "planning contract drift")
            planning.append(d)
        elif job in ("program", "scrutinize"):
            require(analysis and analysis in d["message"]["text"], "wrong analysis brief")
        elif job=="report":
            require(brief in d["message"]["text"], "missing complete writing brief")
        else:
            raise ValueError(job)
    return dict(order=version(original), clauses=len(obligations.parts(request)), allocation=selection,
                calls_checked=contacts, allocation_tokens=sum(sum(p.get("response",{}).get(k,0)
                  for k in ("input","output")) for p in planning))


def study():
    root = Path("records/e63")
    methods = cohort("e63")
    previous = decode(read(Path("records/e62/cycle.json")))
    equipment = {x["equipment"] for group in [*previous["by_round"].values(),methods]
                 for x in group.values()}
    require(len(equipment)==1, "model or budget change")
    used = {x["sha256"] for era in previous["by_round"]
            for x in decode(read(Path("examples",era,"manifest.json")))["orders"]}
    require(not used.intersection(x["sha256"] for x in decode(read(Path("examples/e63/manifest.json")))["orders"]),
            "seen assignment")
    arms = {m:exposure("e63", m) for m in methods}
    briefs = {}
    for m in methods:
        with ZipFile(root/(m+".zip")) as archive:
            briefs[m] = {k:contexts(archive, k, m) for k in arms[m]}
    total = Counter(previous["total_resource_and_attempt_counts"])
    for group in methods.values():
        total.update({k:v for k,v in group.items() if type(v) is int})
    return dict(sealed_e59_e63=dict(total), e63=methods, jobs=arms, contexts=briefs,
                pairs=contrast(arms["lens"], arms["split"]))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study()))
