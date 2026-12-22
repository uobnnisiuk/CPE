"""Pure L0 table, aggregation and document devices. No I/O or model access."""
import csv
import datetime
import io
import json
import re

MASTER = ("equipment_id", "name")
EVENT = ("event_id", "equipment_id", "kind", "duration_min")
METRICS = ("unplanned_count", "unplanned_minutes")
ACTION = "停止記録と発生時の状況を確認し、原因候補を調査してください。"
MAX_ROWS = 1000
_FIELD = r'(?:[^",\r\n]*|"(?:[^"\r\n]|"")*")'
_RECORD = re.compile(rf'{_FIELD}(?:,{_FIELD})*(?:\r\n|\r|\n)?')


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _cell(value):
    _require(type(value) is str and 1 <= len(value) <= 100 and value == value.strip()
             and value.isprintable() and value[0] not in "=+-@", "unsafe or empty CSV cell")


def load_table(text, expected=None):
    """Parse one record per line. Column contracts also cover empty tables."""
    _require(type(text) is str and text, "missing CSV header")
    rows = []
    fields = None
    for line in io.StringIO(text, newline=""):
        _require(_RECORD.fullmatch(line), "invalid CSV quoting")
        try:
            cells = next(csv.reader([line], strict=True))
        except csv.Error as exc:
            raise ValueError("invalid CSV") from exc
        for cell in cells:
            _cell(cell)
        if fields is None:
            _require(cells and len(set(cells)) == len(cells), "missing or duplicate header")
            if expected is not None:
                _require(set(cells) == set(expected), "unexpected CSV columns")
            fields = cells
        else:
            _require(len(rows) < MAX_ROWS and len(cells) == len(fields), "CSV dimensions")
            rows.append(dict(zip(fields, cells, strict=True)))
    return rows


def _validate(rows, fields):
    _require(type(rows) is list and len(rows) <= MAX_ROWS, "row count")
    for row in rows:
        _require(type(row) is dict and row.keys() == set(fields), "row columns")


def _id(value):
    _cell(value)
    _require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", value), "invalid identifier")


def _equipment(row, seen):
    _id(row["equipment_id"])
    _require(row["equipment_id"] not in seen, "duplicate equipment")
    _cell(row["name"])
    _require(not re.search(r"[|\x60<>\\*_\[\]]", row["name"]), "unsafe equipment name")


def _number(value):
    _require(type(value) is str and re.fullmatch("[0-9]{1,9}", value), "invalid number")
    return int(value)


def aggregate(master_rows, event_rows):
    """Validate every event before filtering by kind, including planned stops."""
    _validate(master_rows, MASTER)
    _validate(event_rows, EVENT)
    totals = {}
    for row in master_rows:
        _equipment(row, totals)
        totals[row["equipment_id"]] = dict(row, unplanned_count=0, unplanned_minutes=0)
    seen = set()
    for row in event_rows:
        eid, key, kind = row["event_id"], row["equipment_id"], row["kind"]
        _id(eid)
        _id(key)
        _require(eid not in seen and key in totals, "duplicate event or unknown equipment")
        seen.add(eid)
        _require(kind in ("planned", "unplanned"), "invalid event kind")
        minutes = _number(row["duration_min"])
        if kind == "unplanned":
            totals[key]["unplanned_count"] += 1
            totals[key]["unplanned_minutes"] += minutes
    return [totals[k] for k in sorted(totals)]


def _by_id(rows, classified=True):
    _validate(rows, MASTER + METRICS + (("priority",) if classified else ()))
    seen = set()
    for row in rows:
        _equipment(row, seen)
        seen.add(row["equipment_id"])
        count, minutes = (row[field] for field in METRICS)
        _require(type(count) is int and type(minutes) is int and
                 0 <= count <= MAX_ROWS and 0 <= minutes <= count * 999999999, "bad aggregate")
        if classified:
            _require(row["priority"] in ("NONE", "NORMAL", "HIGH")
                     and (row["priority"] == "NONE") == (minutes == 0), "bad priority")
    return sorted(rows, key=lambda r: r["equipment_id"])


def prioritize(aggregate_rows, high):
    _require(type(high) is int and high > 0, "invalid priority threshold")
    result = []
    for row in _by_id(aggregate_rows, classified=False):
        minutes = row["unplanned_minutes"]
        priority = "HIGH" if minutes >= high else "NORMAL" if minutes else "NONE"
        result.append(dict(row, priority=priority))
    return result


def _date(text):
    _require(type(text) is str and datetime.date.fromisoformat(text).isoformat() == text,
             "invalid date")


def _totals(rows):
    return tuple(sum(row[k] for row in rows) for k in METRICS)


def summary(prioritized, date):
    _date(date)
    rows = _by_id(prioritized)
    count, minutes = _totals(rows)
    equipment = [{k: v for k, v in row.items() if k != "name"} for row in rows]
    return json.dumps(dict(date=date, equipment=equipment, total_unplanned_count=count,
                           total_unplanned_minutes=minutes), ensure_ascii=False,
                      sort_keys=True, indent=2) + "\n"


def _queue(rows):
    return sorted((r for r in rows if r["priority"] != "NONE"),
                  key=lambda r: (r["priority"] != "HIGH", -r["unplanned_minutes"],
                                 r["equipment_id"]))


def _csv(fields, records):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(fields)
    writer.writerows(records)
    return out.getvalue()


def orders(prioritized):
    queue = _queue(_by_id(prioritized))
    return _csv(("equipment_id", "priority", "action"),
                ((r["equipment_id"], r["priority"], ACTION) for r in queue))


def report(prioritized, date):
    _date(date)
    rows = _by_id(prioritized)
    count, minutes = _totals(rows)
    lines = [
        f"# 設備保全日報｜{date}", "",
        f"突発停止は全体で **{count}件・{minutes}分**。計画停止は集計対象外です。", "",
        "## 設備別の突発停止", "",
        "| 設備ID | 設備名 | 件数 | 停止時間（分） | 優先度 |",
        "|---|---|---:|---:|---|",
    ]
    for r in rows:
        lines.append("| {equipment_id} | {name} | {unplanned_count} | "
                     "{unplanned_minutes} | {priority} |".format_map(r))
    lines.extend(["", "## 保全作業票", ""])
    queue = _queue(rows)
    if queue:
        lines.extend(["| 順位 | 設備ID | 設備名 | 優先度 |", "|---:|---|---|---|"])
        for rank, r in enumerate(queue, 1):
            lines.append(f"| {rank} | {r['equipment_id']} | {r['name']} | {r['priority']} |")
    else:
        lines.append("対象なし")
    lines.extend(["", "停止時間だけでは原因を確定できません。" + ACTION, ""])
    return "\n".join(lines)


def group_sum(rows, group, value):
    _cell(group)
    _cell(value)
    _require(group != value and group != "total", "ambiguous column names")
    _require(type(rows) is list and len(rows) <= MAX_ROWS, "row count")
    totals = {}
    for row in rows:
        _require(type(row) is dict and group in row and value in row, "missing column")
        key = row[group]
        _cell(key)
        totals[key] = totals.get(key, 0) + _number(row[value])
    return _csv((group, "total"), ((k, totals[k]) for k in sorted(totals)))
