"""Measure CPE alone. The external two-order handoff is free to the control."""
import csv
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

from cpe.plant import audit, decode, digest, read, require, save_new
from order_trials import Case, run

BEFORE = "afed5cfd69f1ebe3377645aa53513c52f7ab8b4f"
INITIAL = "b6ef8f967a2d913e15ef685b901c29d7efb4eb45"
AFTER = "7b40bedd626ecd14ebede115b286c0a788bf7ac0"
DATA = Path("examples/e18")
NAMES = ("scans", "flora", "builds", "transitlog")


def cohort(phase):
    return {"first": (DATA, NAMES, INITIAL, BEFORE), "repeat": (DATA, NAMES, AFTER, AFTER),
            "confirm": (DATA/"checks", ("ink", "renderfarm"), AFTER, AFTER)}[phase]


def pair(source):
    out = io.BytesIO()
    with ZipFile(source) as z, ZipFile(out, "w") as target:
        for name in ("plan.csv", "actual.csv"):
            target.writestr(ZipInfo(name), z.read(name))
    return out.getvalue()


def parts(text):
    prefix, rest = text.split("の計画実績を照合し、")
    by = prefix.removeprefix("添付CSVから、").split("別に")[0].split("、")
    cost, bounds = rest.split("で調査対象")[0].split("の上限")
    compare = prefix+"の計画実績を照合し、差異表、要確認一覧、概況報告を作成してください。"
    select = f"照合キーを候補に、{cost}の上限{bounds}で差異絶対値の合計を最大化する選定案を作成してください。"
    return compare, select, by, cost


def handoff(path, name, data):
    """No scoring information. Consume the released comparison, never intermediates."""
    request = decode(read(data/"orders.json"))[name]
    _, _, by, cost = parts(request)
    blob = read(path/"delivery.zip")
    require(audit(path)["delivery.zip"] == digest(blob)
            and decode(read(path/"permit.json"))["package"] == digest(blob)
            and decode(read(path/"summary.json"))["status"] == "Delivered", "no release")

    def identity(row):
        return json.dumps([row[k] for k in by], ensure_ascii=False, separators=(",", ":"))

    def rows(data):
        return csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)

    with ZipFile(data/(name+".zip")) as z:
        costs = {identity(row): row[cost] for row in rows(z.read("effort.csv"))}
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["照合キー", cost, "差異絶対値"])
    with ZipFile(io.BytesIO(blob)) as z:
        for row in rows(z.read("comparison.csv")):
            key = identity(row)
            writer.writerow([key, costs.pop(key), abs(int(row["差異"]))])
    require(not costs, "unmatched handoff")
    return out.getvalue().encode()


def schedule(root, phase):
    data, names, new, split = cohort(phase)
    jobs = decode(read(data/"orders.json"))
    for name in names:
        for arm, ref in (("old", BEFORE), ("new", new)):
            yield Case(arm+"-"+name, data/(name+".zip"), jobs[name], ref)
    for i in range(2):
        for name in names:
            compare, select, _, _ = parts(jobs[name])
            for arm in (("all", "split") if i else ("split", "all")):
                key = f"{name}-{i}"
                if arm == "all":
                    yield Case(key+"-all", data/(name+".zip"), jobs[name], new)
                else:
                    yield Case(key+"-pair", root/(name+".zip"), compare, split)
                    yield Case(key+"-select", root/(key+".csv"), select, split)


def produce(root, phase):
    data, names, _, _ = cohort(phase)
    for name in names:
        save_new(root/(name+".zip"), pair(data/(name+".zip")))

    def bridge(case, path):
        if case.key.endswith("-pair"):
            key = case.key.removesuffix("-pair")
            save_new(root/(key+".csv"), handoff(path, key.split("-")[0], data))

    run(root/"final", schedule(root, phase), after_seal=bridge)


if __name__ == "__main__":
    produce(Path(sys.argv[1]), sys.argv[2])
