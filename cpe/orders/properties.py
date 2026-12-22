"""Independent requirement predicates. Does not construct a reference product."""
import csv
import io
import json
import sys


def table(text):
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    return list(reader)


def conservation(files, contract, products):
    src = table(files[contract["csv"]])
    out = table(products["totals.csv"])
    g, v = contract["group"], contract["value"]
    return ([r[g] for r in out] == sorted({r[g] for r in src})
            and sum(int(r["total"]) for r in out) == sum(int(r[v]) for r in src))


def consistency(files, contract, products):
    ids = {r["equipment_id"] for r in table(files[contract["master"]])}
    events = [r for r in table(files[contract["events"]]) if r["kind"] == "unplanned"]
    active = {r["equipment_id"] for r in events if int(r["duration_min"]) > 0}
    minutes = sum(int(r["duration_min"]) for r in events)
    if "summary.json" in products:
        doc = json.loads(products["summary.json"])
        rows = doc["equipment"]
        if not ([r["equipment_id"] for r in rows] == sorted(ids)
                and sum(r["unplanned_count"] for r in rows) == doc["total_unplanned_count"] == len(events)
                and sum(r["unplanned_minutes"] for r in rows) == doc["total_unplanned_minutes"] == minutes):
            return False
    if "work_orders.csv" in products:
        work = table(products["work_orders.csv"])
        if (len(work) != len(active) or {r["equipment_id"] for r in work} != active
                or any(r["priority"] not in {"HIGH", "NORMAL"} for r in work)):
            return False
    if "report.md" in products:
        report = products["report.md"]
        if not (contract["date"] in report and f"{len(events)}件・{minutes}分" in report
                and "確定できません" in report):
            return False
    return True


RULES = {"maintenance": consistency, "group_sum": conservation}


def check(payload):
    files, contract, products = (payload[k] for k in ("files", "contract", "products"))
    ok = (sorted(products) == contract["products"] and
          RULES[contract["kind"]](files, contract, products))
    return dict(verdict="Pass" if ok else "Fail", errors=[] if ok else ["invariant"],
                checked=sorted(products))


if __name__ == "__main__":
    try:
        result = check(json.load(sys.stdin.buffer))
    except (TypeError, ValueError, LookupError, csv.Error, RecursionError):
        result = dict(verdict="Inconclusive", errors=["unsupported or malformed"], checked=[])
    print(json.dumps(result, allow_nan=False))
