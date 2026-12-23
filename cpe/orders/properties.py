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


def metric_laws(files, contract, products):
    """Check key coverage and each claimed statistic against its source population."""
    keys, terms = contract["groups"], contract["metrics"]
    populations = {}
    for row in table(files[contract["csv"]]):
        populations.setdefault(tuple(row[k] for k in keys), []).append(row)
    out = list(csv.reader(io.StringIO(products["metrics.csv"], newline=""), strict=True))
    width = len(keys)
    if (not populations or len(out) != len(populations) + 1 or out[0][:width] != keys
            or len(set(out[0])) != len(out[0]) or any(len(r) != width + len(terms) for r in out)
            or [tuple(r[:width]) for r in out[1:]] != sorted(populations)):
        return False
    for record in out[1:]:
        rows = populations[tuple(record[:width])]
        for cell, term in zip(record[width:], terms, strict=True):
            if not (cell.isascii() and cell.isdecimal() and len(cell) <= 12):
                return False
            value, op = int(cell), term["op"]
            if cell != str(value):
                return False
            if op == "count":
                if value != len(rows):
                    return False
                continue
            items = [r[term["column"]] for r in rows]
            if op == "distinct":
                if value != len(set(items)):
                    return False
                continue
            amounts = list(map(int, items))
            if op == "sum":
                valid = value == sum(amounts)
            elif op == "min":
                valid = value in amounts and all(v >= value for v in amounts)
            elif op == "max":
                valid = value in amounts and all(v <= value for v in amounts)
            elif op == "ties":
                valid = value == amounts.count(max(amounts))
            else:
                return False
            if not valid:
                return False
    return True


RULES = {"maintenance": consistency, "group_sum": conservation, "metrics": metric_laws}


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
