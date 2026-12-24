"""Check the transfer, equipment changes and derived cards on top of a full studio replay."""
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

from cpe.plant import HERE, decode, encode, read, require, version
from cpe.studio import field, tables
from learn_measurements import extract
from study_freedom import summarize


def controls():
    checks = {}
    for mode in ("desk", "query"):
        with ZipFile(Path("records", "e59", mode+".zip")) as z:
            ws = decode(z.read("pilot/runs/job/g3.json"))["material"]["workspace"]
            order = decode(z.read("pilot/input.json"))
            for name, item in ws["observations"].items():
                row = item["data"]
                current = tables.run(order, row["method"], row["program"])
                checks[mode+"/"+name] = current == row["result"]
    return checks


def study(root, mode):
    bank = read(HERE/field.SLOT)
    require(bank == encode(extract("e59")), "incorrect historical basis")
    counts = summarize(root)
    result = {}
    with ZipFile(root/(mode+".zip")) as z:
        for key, group in counts["orders"].items():
            prefix = key+"/runs/job/"
            order = decode(z.read(key+"/input.json"))
            goal = decode(z.read(prefix+"objective.json"))
            trace = [decode(line) for line in z.read(prefix+"events.jsonl").splitlines()]
            model = SimpleNamespace(profile=goal["installation"])
            cell = SimpleNamespace(guard=SimpleNamespace(pins=SimpleNamespace(raw={field.SLOT:bank})),
                                   inference_limits=goal["limits"], model=model)
            prior = field.memory(cell, order)
            attempts, route, failed, measures = [], [], [], []
            review, derived, writing, selected = [], None, [], None
            for event in trace:
                item = event["details"]
                if event["event"] == "Route":
                    p = item["proposal"]
                    route.append(p["action"])
                    if "cold" in p:
                        require(p["prior"] == [x["receipt"] for x in prior] and
                                p["failed"] == failed and p["cold"] == field.choose(order, [], failed)
                                and p["action"] == field.choose(order, prior, failed), "decision mismatch")
                        attempts.append(p)
                    else:
                        selected = p["source"]
                if event["event"] == "Tool":
                    if item["device"].startswith("measure-"):
                        op = attempts[-1]["action"]
                        require(item["device"] == tables.DEVICES[op].identity, "equipment")
                        measures.append(item["result"]["status"])
                        if measures[-1] != "sensitive":
                            failed.append(op)
                    if item["device"] == field.DEVICE.identity:
                        derived = item["result"]
                if event["event"] == "Inference" and item["state"] == "ok":
                    if item["node"] == "scrutinize":
                        vote = field.review("", {"program":"", "result":{}},
                                            lambda *args:item["response"]["text"])
                        review.append(vote["action"])
                        if review[-1] != "keep":
                            failed.append(attempts[-1]["action"])
                    elif item["node"] == "report":
                        writing.append(item["message"]["text"])
            material = decode(z.read(prefix+"g3.json"))["material"]
            warnings = []
            if material:
                ws = material["workspace"]
                require(review[-1] == "keep" and all(b["ref"] == selected for b in ws["bindings"].values()),
                        "selection mismatch")
                if derived is not None:
                    entry = next(x for x in ws["observations"].values() if x["ref"] == selected)
                    require(derived == field.relations(order, entry, selected), "wrong parent")
                    if derived["columns"]:
                        require(writing and all(field.handoff(derived) in p for p in writing),
                                "handoff missing")
                warnings = [h["observation"]["untraced"] for h in ws["history"]
                            if h["operation"] == "inspect figures"]
            result[key] = dict(receipts=len(prior), route=route, measurements=measures, reviews=review,
                               equipment_changes=sum(a["action"]!=a["cold"] for a in attempts),
                               relations=derived, writing=len(writing), untraced=warnings,
                               delivered=group[mode]["delivered"])
    return dict(e59_controls_remeasured=controls(), jobs=result)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    modes = decode(read(root/"campaign.json"))["modes"]
    sys.stdout.buffer.write(encode({mode: study(root,mode) for mode in modes if mode in ("field","lens","split")}))
