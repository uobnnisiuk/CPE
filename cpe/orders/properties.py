"""Independent requirement predicates. Does not construct a reference product."""
import csv
import io
import json
import re
import sys


def table(text):
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    return list(reader)


def conservation(files, contract, products, *, request=None):
    src = table(files[contract["csv"]])
    out = table(products["totals.csv"])
    g, v = contract["group"], contract["value"]
    return ([r[g] for r in out] == sorted({r[g] for r in src})
            and sum(int(r["total"]) for r in out) == sum(int(r[v]) for r in src))


def consistency(files, contract, products, *, request=None):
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


def metric_laws(files, contract, products, *, request=None):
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


def balances(text, keys, column):
    """Count duplicates and keep zero-valued keys. No generated table is used as input."""
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    names = next(reader, [])
    if (len(names) != len(set(names)) or not set(keys + [column]) <= set(names)
            or any("別に" in k or not re.fullmatch(
                "[A-Za-z一-龥ぁ-んァ-ヶ_][A-Za-z一-龥ぁ-んァ-ヶ_0-9]{0,39}", k) for k in names)):
        raise ValueError("source columns")
    indices = [names.index(k) for k in keys]
    amount = names.index(column)
    summary = {}
    for line, cells in enumerate(reader, 1):
        if (line > 1000 or len(cells) != len(names)
                or not re.fullmatch("[0-9]{1,9}", cells[amount])
                or any(not 1 <= len(x) <= 100 or not x.isprintable() or x != x.strip()
                       or x[0] in "=+-@" for x in cells)):
            raise ValueError("source cells")
        key = tuple(cells[i] for i in indices)
        summary[key] = summary.get(key, 0) + int(cells[amount])
    if not summary:
        raise ValueError("empty source")
    return summary


def comparison_laws(files, contract, products, *, request):
    """Verify population, order, priority, field balance and every report claim."""
    keys, column = contract["groups"], contract["column"]
    fields = ["計画", "実績", "差異", "照合区分"]
    if (type(request) is not str or len(request) > 500 or type(products) is not dict
            or contract.keys() != {"kind", "groups", "column", "plan", "actual", "products"}
            or set(files) != {"plan.csv", "actual.csv"}
            or contract["plan"] != "plan.csv" or contract["actual"] != "actual.csv"
            or type(keys) is not list or not 1 <= len(keys) <= 2 or len(set(keys)) != len(keys)
            or set(keys).intersection(["順位", column] + fields)):
        return False
    request = re.sub(r"\s", "", request).removeprefix("添付CSVから、").removesuffix("。")
    prefix = "、".join(keys) + "別に" + column + "の計画実績を照合し、"
    suffix = "を作成してください"
    if not request.startswith(prefix) or not request.endswith(suffix):
        return False
    titles = {"comparison.csv": "差異表", "review.csv": "要確認一覧", "brief.txt": "概況報告"}
    if sorted(request[len(prefix):-len(suffix)].split("、")) != sorted(titles[k] for k in products):
        return False

    planned = balances(files["plan.csv"], keys, column)
    actual = balances(files["actual.csv"], keys, column)
    groups = planned.keys() | actual.keys()
    both = planned.keys() & actual.keys()

    def delta(key):
        return actual.get(key, 0) - planned.get(key, 0)

    def category(key):
        if key in both:
            return "両方"
        return "実績のみ" if key in actual else "計画のみ"

    def priority(key):
        return key in both, -abs(delta(key)), key

    review = {k for k in groups if k not in both or delta(k)}
    for name in ("comparison.csv", "review.csv"):
        if name not in products:
            continue
        ranked = name == "review.csv"
        expected = review if ranked else groups
        rows = list(csv.reader(io.StringIO(products[name], newline=""), strict=True))
        header = (["順位"] if ranked else []) + keys + fields
        if len(rows) != 1 + len(expected) or rows[0] != header:
            return False
        # Validate the input's own representation before checking its meaning.
        stream = io.StringIO(newline="")
        csv.writer(stream, lineterminator="\n").writerows(rows)
        if stream.getvalue() != products[name]:
            return False
        seen = set()
        previous = None
        for rank, row in enumerate(rows[1:], 1):
            if len(row) != len(header) or (ranked and row[0] != str(rank)):
                return False
            key = tuple(row[int(ranked):-4])
            if key not in expected or key in seen:
                return False
            order = priority(key) if ranked else key
            if previous is not None and order <= previous:
                return False
            previous = order
            seen.add(key)
            if row[-4:] != [str(planned.get(key, 0)), str(actual.get(key, 0)),
                            str(delta(key)), category(key)]:
                return False

    if "brief.txt" in products:
        lines = products["brief.txt"].split("\n")
        p, a = sum(planned.values()), sum(actual.values())
        if (len(lines) != 9 or lines[-1] or lines[0] != column + "の計画実績照合"
                or lines[1] != "集計単位 " + "、".join(keys) or lines[2] != f"計画合計 {p}"
                or lines[3] != f"実績合計 {a}" or lines[4] != f"差異合計 {a - p}"
                or lines[5] != (f"照合対象 {len(groups)}組（両方 {len(both)}、"
                                f"計画のみ {len(planned)-len(both)}、実績のみ {len(actual)-len(both)}）")
                or lines[6] != f"要確認 {len(review)}組"):
            return False
        if not review:
            return lines[7] == "最初の確認対象 なし"
        first = min(review, key=priority)
        label = json.dumps(first, ensure_ascii=False, separators=(",", ":"))
        return lines[7] == f"最初の確認対象 {label}（{category(first)}、差異 {delta(first)}）"
    return True


RULES = {"maintenance": consistency, "group_sum": conservation,
         "metrics": metric_laws, "comparison": comparison_laws}


def check(payload):
    files, contract, products = (payload[k] for k in ("files", "contract", "products"))
    if re.sub(r"\s", "", payload.get("request", "")).startswith("添付CSVから、"):
        if "group" in contract or len(contract.get("groups", ())) == 1:
            for source in files.values():
                if "添付CSVから" in next(csv.reader(io.StringIO(source)), []):
                    raise ValueError("ambiguous source prefix")
    ok = (sorted(products) == contract["products"] and
          RULES[contract["kind"]](files, contract, products, request=payload.get("request")))
    return dict(verdict="Pass" if ok else "Fail", errors=[] if ok else ["invariant"],
                checked=sorted(products))


if __name__ == "__main__":
    try:
        result = check(json.load(sys.stdin.buffer))
    except (TypeError, ValueError, LookupError, csv.Error, RecursionError):
        result = dict(verdict="Inconclusive", errors=["unsupported or malformed"], checked=[])
    print(json.dumps(result, allow_nan=False))
