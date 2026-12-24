"""Run the original hidden inspection on ALL sealed maintenance drafts. No feedback or permit."""
import ast
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from exam_studio import evaluate
from study_freedom import summarize


def study(era, exam):
    root = Path("records",era)
    stats = summarize(root)
    criteria = decode(read(root/"results.json"))["criteria"]
    results = {}
    for arm in stats["totals"]:
        with ZipFile(root/(arm+".zip")) as z:
            for key,group in stats["orders"].items():
                order = decode(z.read(key+"/input.json"))
                if order["kind"]!="maintenance":
                    continue
                file = key+".exam.json"
                raw = read(exam/file)
                require(digest(raw)==criteria[file], "incorrect independent tests")
                tests = decode(raw)
                work = decode(z.read(key+"/runs/job/g3.json"))["material"]
                summary = results.setdefault(key,{})[arm] = dict(versions=[])
                if not work:
                    continue
                ws = work["workspace"]
                def inspect(product):
                    return dict(candidate=version(product),closed=evaluate(order,product,tests)["verdict"])
                for receipt in ws["versions"]:
                    value = ws["shelf"][receipt["name"]]
                    grade = inspect(value)
                    require(grade["candidate"]==receipt["digest"],"unknown version")
                    summary["versions"].append(dict(**grade,public=receipt["check"]["verdict"]))
                g = work.get("reasoning",{}).get("graph",{})
                for item in g.get("nodes",{}).values():
                    if item["kind"]=="alternative":
                        summary["alternative"] = inspect(item["value"])
                if arm in ("mirror","splice","loom","pickup","refit") and work.get("reasoning"):
                    trace = work["reasoning"]
                    for item in g.get("nodes",{}).values():
                        if item["kind"]!="interpretation":
                            continue
                        decision = item["value"]
                        if "difference" not in decision:
                            continue
                        from cpe.studio import differential, preserve
                        witness = decision["difference"]
                        after = differential.contrast(order, work["current"], order["files"]["module.py"],
                                                      preserve.probes(order))
                        matches = [r for r in after["comparisons"] if r["input"]==witness["input"]]
                        require(len(matches)==1 and matches[0]["alternative"]==witness["installed"],
                                "installed behavior unavailable")
                        summary["selected"] = dict(
                            input=witness["input"], modified=trace["before"]!=work["current"],
                            changed_ast=ast.dump(ast.parse(trace["before"]))!=ast.dump(ast.parse(work["current"])),
                            changed_output=matches[0]["original"]!=witness["candidate"],
                            restored=matches[0]["equal"], trial_executions=after["executions"])
                for field,i in (("first",0),("current",-1)):
                    item = summary["versions"][i]
                    require(version(work[field])==item["candidate"] and
                            (item["closed"]=="Pass")==group[arm][field], "grade mismatch")
    return results


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1],Path(sys.argv[2]))))
