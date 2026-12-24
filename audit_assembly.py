"""Independent read-back of composition decisions after sealed studio replay."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import HERE, decode, digest, encode, read, require, version
from cpe.studio import methods
from study_freedom import summarize


def inspect(archive, key, mode, bank):
    prefix = key+"/runs/job/"
    def load(name):
        return decode(archive.read(prefix+name+".json"))
    order = load("g1")["order"]
    material = load("g3")["material"]
    if not material:
        return None
    ws = material["workspace"]
    events = list(map(decode, archive.read(prefix+"events.jsonl").splitlines()))
    approvals = [e["details"] for e in events if e["event"] == "Composition"]
    decisions = ws["decisions"]
    require(decisions and len(approvals) == len(decisions), "decision count")
    available = {version(case):case for case in bank["cases"]}
    revisions = ws["versions"]
    output = []
    for index, (approval, item) in enumerate(zip(approvals, decisions)):
        base = dict(item, notes=[])
        base.pop("trials", None)
        require(approval["plan"] == version(base) and approval["stages"] == item["stages"], "approval")
        phase = item["state"]["phase"]
        selection = item["memory"]
        require((mode in ("transfer","workshop")) == (selection is not None), "arm leakage")
        prefix_rows = ws["history"][:item["observations"]]
        require(methods.features(order, phase, prefix_rows) == item["state"], "future observation")
        parent = next((h["detail"] for h in reversed(prefix_rows) if h["operation"] == "draft"), None)
        require(parent == item["parent"], "parent")
        if selection is not None:
            require(selection["source"] == version(bank) == methods.APPROVED, "edition")
            for token in selection["cases"]:
                sample = available[token]
                require(sample["input"] != version(order) and sample["state"]["phase"] == phase,
                        "inapplicable transfer")
        for note in item["notes"]:
            require(note["source"] == version(order) and note["scope"] in ("hypothesis", "withheld"), "note")
            if note["name"]:
                require(version(ws["shelf"][note["name"]]) == note["digest"], "detached inference")
        output.append(dict(phase=phase, observation=item["state"]["signal"], method=item["method"],
                           harness=item["view"], chain=item["stages"], reasons=item["reasons"],
                           skipped=item["omitted"], hypothesis_count=len(item["notes"]),
                           match=selection and selection["scores"], remaining=item["left"]["calls"]))
    return dict(decisions=output, public=[x["check"]["verdict"] for x in revisions],
                revision_count=len(revisions), review=(material.get("challenge") or {}).get("decision",{}).get("action")
                if (material.get("challenge") or {}).get("decision") else None)


def audit(era):
    source = read(HERE/methods.SLOT)
    bank = decode(source)
    root = Path("records")/era
    report = summarize(root)
    require(era not in bank["sources"] and digest(source) == methods.APPROVED, "source chronology")
    trials = {}
    for key, arms in report["orders"].items():
        for mode in ("fluid", "transfer", "workshop"):
            if mode in arms:
                with ZipFile(root/(mode+".zip")) as archive:
                    row = inspect(archive, key, mode, bank)
                trials.setdefault(key, {})[mode] = row
    return dict(source=methods.APPROVED, past_orders=len({x["input"] for x in bank["cases"]}),
                past_runs=len(bank["cases"])//2, trials=trials)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(audit(sys.argv[1])))
