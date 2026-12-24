"""Descriptive history for the E77 study. Never feed product labels to production."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require


def history():
    totals, kinds, paired, models = Counter(), {}, set(), Counter()
    changes, epochs = [], {}
    for era in range(49, 77):
        for path in sorted(Path("records").glob("e"+str(era)+"*/results.json")):
            cohort = path.parent.name
            data = decode(read(path))
            orders = decode(read(Path("examples",cohort,"manifest.json")))["orders"]
            pins = {item["key"]:item["sha256"] for item in orders}
            n = 0
            for mode, group in data["arms"].items():
                archive = path.parent/(mode+".zip")
                require(group.keys()==pins.keys() and digest(read(archive))==data["archives"][mode],cohort)
                with ZipFile(archive) as z:
                    for k,row in group.items():
                        raw = z.read(k+"/input.json")
                        require(digest(raw)==pins[k], "order")
                        job = k+"/runs/job/"
                        manifest = z.read(job+"manifest.json")
                        require(digest(manifest)==row["manifest"], "job")
                        def load(name):
                            body = z.read(job+name)
                            require(digest(body)==decode(manifest)[name], "hash")
                            return decode(body)

                        models[load("objective.json")["installation"]["model_sha256"]] += 1
                        kind = decode(raw)["kind"]
                        grades = row["grades"]
                        stats = kinds.setdefault(kind, Counter())
                        result = Counter(orders=1)
                        n += 1
                        if not {"first","current"} <= grades.keys():
                            result["incomplete"] += 1
                        else:
                            a,b = grades["first"], grades["current"]
                            work = load("g3.json")["material"]
                            require(digest(work["first"].encode())==a["product"] and
                                    digest(work["current"].encode())==b["product"], "binding")
                            paired.add((pins[k], a["product"]))
                            result["paired"] += 1
                            changed = int(a["product"]!=b["product"])
                            result["changed"] += changed
                            result["first_pass"] += int(a["passed"])
                            result["final_pass"] += int(b["passed"])
                            result["delivered"] += int(bool(row["file"]))
                            if a["passed"]!=b["passed"]:
                                outcome = "rescue" if b["passed"] else "loss"
                                result[outcome] += 1
                                changes.append(dict(cohort=cohort, key=k, mode=mode, outcome=outcome,
                                                    delivered=bool(row["file"]), changed=bool(changed)))
                        stats.update(result)
                        totals.update(result)
            epochs[cohort] = n
    return dict(cohorts=epochs, model_weights=models, totals=totals, by_kind=kinds,
                transitions=changes, distinct_order_and_first_among_pairs=len(paired))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(history()))
