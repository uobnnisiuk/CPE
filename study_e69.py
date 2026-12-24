"""Cost and delivery reconciliation, separate known orders and comparisons."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import require, read, decode, encode, version
from study_freedom import summarize


def study():
    costs, fresh, methods = Counter(), {}, {}
    known = {"e64","e67","e68","e69"}
    equipment, blinded = set(), set()
    for era in ("e64","e65","e66","e67","e67x","e68","e68x","e69","e69x"):
        root = Path("records",era)
        summary = summarize(root)
        require(summary==decode(read(root/"comparison.json")), "inconsistent summaries")
        report = decode(read(root/"results.json"))
        for arm, total in summary["totals"].items():
            r = total["resources"]
            costs.update(r)
            costs.update(dict(jobs=total["n"],dispatches=total["delivered"]))
            methods[era+"/"+arm] = dict(total=total["n"], sent=total["delivered"],
                                        calls=r["calls"],tools=r["tools"],wall_ns=r["wall_ns"],
                                        input=r["input_tokens"],output=r["output_tokens"])
            with ZipFile(root/(arm+".zip")) as z:
                for key,row in summary["orders"].items():
                    goal = decode(z.read(key+"/runs/job/objective.json"))
                    equipment.add(version([goal["installation"],goal["limits"]]))
                    require(all(value<=goal["limits"][k] for k,value in row[arm]["used"].items()),
                            "limit exceeded")
                    for item in report["arms"][arm][key]["grades"].values():
                        if item["votes"]:
                            blinded.add((era,key,item["product"]))
            if era not in known:
                for key,row in summary["orders"].items():
                    fresh.setdefault(era+"/"+key,{})[arm]=row[arm]["delivered"]
    require(len(equipment)==1,"changed comparison equipment")
    # Each order counts once in the paired outcome, even if both variants deliver.
    wins = Counter()
    for key,arms in fresh.items():
        require(len(arms)==2,"unpaired order")
        ok,trial = arms.values()
        wins["both" if ok and trial else "regressed" if ok else "rescued" if trial else "neither"]+=1
    return dict(equipment=equipment.pop(), including_known=dict(costs), arms=methods,
                paired_control_first=[dict(order=k, control=list(arms)[0], experiment=list(arms)[1],
                                           delivered=arms) for k,arms in fresh.items()],
                descriptive_only=dict(wins), anonymous_votes=2*len(blinded))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
