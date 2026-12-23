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


def _proposal_rows(text, header):
    if type(text) is not str:
        raise ValueError("invalid output")
    rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    if stream.getvalue() != text or not rows or rows[0] != header.split(","):
        raise ValueError("noncanonical output")
    return rows[1:]


def selection_valid(products, items, limits, key, cost, score):
    """Certify a proposed feasible set against a scalar bound for each capacity."""
    if (type(products) is not dict or set(products) != {"choices.csv", "scenarios.csv", "decision.txt"}
            or not 1 <= len(items) <= 128 or type(limits) is not list or not 1 <= len(limits) <= 5
            or not all(type(n) is int and 1 <= n <= 2000 for n in limits)
            or any(b <= a for a, b in zip(limits, limits[1:]))):
        return False

    # Each value point outweighs the full possible spend difference.
    # At equal cost neither list can be a proper prefix (positive costs).
    # The first differing ID thus decides the tie via its membership bit.
    cap = max(limits)
    bound = [0] * (cap + 1)
    weight = {}
    for rank, name in enumerate(sorted(items)):
        charge, gain = items[name]
        if type(charge) is not int or charge <= 0 or type(gain) is not int or gain < 0:
            return False
        bit = 1 << (len(items) - 1 - rank)
        weight[name] = ((gain * (cap + 1) - charge) << len(items)) + bit
        for b in range(cap, charge - 1, -1):
            bound[b] = max(bound[b], bound[b - charge] + weight[name])

    selected = {n: [] for n in limits}
    last = None
    for raw, name, charge, gain in _proposal_rows(products["choices.csv"], "上限,候補,消費量,価値"):
        if raw not in {str(n) for n in limits} or name not in items:
            return False
        n = int(raw)
        if (last is not None and last >= (n, name)) or (charge, gain) != tuple(map(str, items[name])):
            return False
        last = n, name
        selected[n].append(name)
    rows = _proposal_rows(products["scenarios.csv"], "上限,選定数,消費合計,残枠,価値合計,価値増分")
    prose = products["decision.txt"]
    if len(rows) != len(limits) or type(prose) is not str:
        return False
    lines = prose.split("\n")
    if (len(lines) != len(rows) + 4 or lines[0] != score + "の最大化案"
            or lines[1] != f"候補 {key}（{len(items)}件）／制約 {cost}"
            or lines[-2:] != ["各上限は独立した提案です。", ""]):
        return False
    prev = 0
    for i, n in enumerate(limits):
        names = selected[n]
        used = sum(items[k][0] for k in names)
        value = sum(items[k][1] for k in names)
        if used > n or sum(weight[k] for k in names) != bound[n]:
            return False
        if (rows[i] != list(map(str, (n, len(names), used, n-used, value, value-prev)))
                or lines[i+2] != (f"上限 {n}　選定 {len(names)}件　消費 {used}　残枠 {n-used}　"
                                  f"価値 {value}（増分 {value-prev}）")):
            return False
        prev = value
    return True


def selection_laws(files, contract, products, *, request):
    key, cost, score = contract["key"], contract["cost"], contract["score"]
    src, limits = contract["csv"], contract["limits"]
    if (type(request) is not str or len(request) > 500 or type(files) is not dict
            or type(src) is not str or src[-4:].lower() != ".csv" or set(files) != {src}
            or type(files[src]) is not str or type(limits) is not list or not 1 <= len(limits) <= 5
            or any(type(n) is not int or not 1 <= n <= 2000 for n in limits)
            or contract.keys() != {"kind", "key", "cost", "score", "csv", "limits", "products"}
            or len({key, cost, score}) != 3
            or any("の上限" in x or "で" in x for x in (key, cost, score))):
        return False
    body = re.sub(r"\s", "", request).removeprefix("添付CSVから、").removesuffix("。")
    if body != (key + "を候補に、" + cost + "の上限" + "、".join(map(str, limits))
                + "で" + score + "の合計を最大化する選定案を作成してください"):
        return False

    # One record per physical line. Reject a quote inside a bare field
    # (accepted even in strict mode by csv.reader).
    reader = csv.reader(io.StringIO(files[src], newline=""), strict=True)
    names = next(reader, [])
    if (len(names) != len(set(names)) or not {key, cost, score} <= set(names)
            or not all(re.fullmatch("[A-Za-z一-龥ぁ-んァ-ヶ_][A-Za-z一-龥ぁ-んァ-ヶー_0-9]{0,39}", s)
                       for s in names)):
        return False
    id_col, cost_col, score_col = map(names.index, (key, cost, score))
    items = {}
    for row in reader:
        if (len(items) >= 128 or len(row) != len(names) or row[id_col] in items
                or not all(0 < len(x) <= 100 and x.isprintable() and x == x.strip()
                           and x[0] not in "=+-@" for x in row)
                or any(not re.fullmatch("[0-9]{1,9}", row[i]) for i in (cost_col, score_col))):
            return False
        items[row[id_col]] = int(row[cost_col]), int(row[score_col])
    quoted = re.compile(r'(^|,)"(?:[^"]|"")*"(?=,|$)')
    for line in io.StringIO(files[src], newline=""):
        if '"' in quoted.sub("", line.rstrip("\r\n")):
            return False
    return selection_valid(products, items, limits, key, cost, score)


def investigation_laws(files, contract, products, *, request):
    """Bind each selected ID to the same raw population as the reconciliation."""
    keys, value = contract["groups"], contract["column"]
    cost, limits = contract["cost"], contract["limits"]
    names = {"brief.txt", "comparison.csv", "review.csv"}
    if (type(request) is not str or len(request) > 500
            or type(files) is not dict or set(files) != {"plan.csv", "actual.csv", "effort.csv"}
            or type(products) is not dict or set(products) != names | {
                "choices.csv", "decision.txt", "scenarios.csv"}
            or not all(type(text) is str for text in products.values())
            or contract.keys() != {"kind", "groups", "column", "plan", "actual", "products",
                                   "effort", "cost", "limits"}
            or contract["effort"] != "effort.csv" or contract["plan"] != "plan.csv"
            or contract["actual"] != "actual.csv"
            or type(keys) is not list or not 1 <= len(keys) <= 2
            or cost in {"差異絶対値", "照合キー"}
            or len(set(keys + [cost, value])) != len(keys) + 2
            or any("の上限" in k or "別に" in k or "で" in k for k in keys + [cost, value])
            or type(limits) is not list or not 1 <= len(limits) <= 5
            or any(type(n) is not int or not 1 <= n <= 2000 for n in limits)):
        return False
    body = re.sub(r"\s", "", request).removeprefix("添付CSVから、").removesuffix("。")
    prefix = "、".join(keys) + "別に" + value + "の計画実績を照合し、"
    if body != (prefix + cost + "の上限" + "、".join(map(str, limits))
                + "で調査対象の差異絶対値の合計を最大化する選定案を作成してください"):
        return False
    quoted = re.compile(r'(^|,)"(?:[^"]|"")*"(?=,|$)')
    for text in files.values():
        if any('"' in quoted.sub("", line.rstrip("\r\n")) for line in io.StringIO(text, newline="")):
            return False

    pair = {k: files[k] for k in ("plan.csv", "actual.csv")}
    sub = dict(kind="comparison", plan="plan.csv", actual="actual.csv", groups=keys,
               column=value, products=sorted(names))
    order = "添付CSVから、" + prefix + "差異表、要確認一覧、概況報告を作成してください"
    if not comparison_laws(pair, sub, {k: products[k] for k in names}, request=order):
        return False
    # Count physical effort records before deduplication. Even a zero delta
    # must have exactly one charge. A missing row cannot be inferred.
    effort = files["effort.csv"]
    charges = balances(effort, keys, cost)
    if len(charges) > 128 or len(charges) + 1 != sum(1 for _ in io.StringIO(effort, newline="")):
        return False
    plan = balances(files["plan.csv"], keys, value)
    actual = balances(files["actual.csv"], keys, value)
    if charges.keys() != plan.keys() | actual.keys():
        return False
    items = {json.dumps(k, ensure_ascii=False, separators=(",", ":")):
             (charge, abs(actual.get(k, 0) - plan.get(k, 0))) for k, charge in charges.items()}
    return selection_valid({k: products[k] for k in products.keys() - names},
                           items, limits, "照合キー", cost, "差異絶対値")


RULES = {"maintenance": consistency, "group_sum": conservation,
         "metrics": metric_laws, "comparison": comparison_laws, "selection": selection_laws,
         "investigation": investigation_laws}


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
