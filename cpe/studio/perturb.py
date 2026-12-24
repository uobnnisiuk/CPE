"""A field contrast on a frozen measurement. Neither outcome proves correctness."""
import csv
import io

from ..plant import Halt, require, version
from ..resources import Device, Need
from . import tables

PERTURB = Need("perturb", "table", "observation/1", "field-contrast/1", "production")
VALUES = (0, 1_000_000)


def options(order):
    return [name+"."+col for name, table in tables.catalog(order).items()
            for col, kind in zip(table["columns"], table["types"], strict=True)
            if kind == "int" and col.lower() not in ("id", "key") and
            not col.lower().endswith(("_id", "_key")) and not col.endswith(("ID","Key","Id"))]


def replace(order, key, value):
    name, column = key.split(".")
    filename = name+".csv"
    head, *rows = tables.parse(order["files"][filename])
    i = head.index(column)
    for row in rows:
        row[i] = value
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows([head, *rows])
    return dict(order, files={**order["files"], filename: stream.getvalue()})


def output(result):
    # Preserve export order and multiplicity. An empty filtered result is observable.
    if (result["status"] not in ("sensitive", "inconclusive")
            or None in result["changed_on_removal"].values()
            or any(x is None for row in result["rows"] for x in row)):
        return None
    return version([result["columns"], [list(map(str, row)) for row in result["rows"]]])


def probe(order, entry, ref, key):
    frozen = tables.retrieve(order, entry, ref)
    require(type(key) is str and key in options(order), "invalid contrast field")
    data = entry["data"]
    args = data["method"], data["program"]
    replay = tables.run(order, *args)
    baseline = output(replay)
    report = dict(parent=ref, key=key, status="unavailable", baseline=baseline, controls=[],
                  scope="ordered output under two field replacements only, no proof of correctness",
                  unknown_counts=int("executions" not in replay), invocations=1, executions=replay.get("executions", 0))
    if baseline is None or version(replay) != version(frozen):
        return report
    for value in VALUES:
        try:
            result = tables.run(replace(order, key, value), *args)
            report["invocations"] += 1
            report["unknown_counts"] += int("executions" not in result)
        except Halt:  # The modified CSV can exceed the attachment budget.
            result = dict(status="unavailable")
        digest = output(result)
        count = result.get("executions", 0)
        report["executions"] += count
        status = "unavailable" if digest is None else "changed" if digest != baseline else "unchanged"
        report["controls"].append(dict(value=value, digest=digest, status=status, executions=count))
    states = {item["status"] for item in report["controls"]}
    if "changed" in states:
        report["status"] = "changed"
    elif states=={"unchanged"}:
        report["status"] = "unchanged"
    return report


DEVICE = Device("perturb/1", PERTURB, frozenset({"L1"}), probe)


def hypothesis(brief, order, infer):
    """Ask about the requested measure before showing the proposed computation."""
    from . import links
    keys = options(order)
    if not keys:
        return None
    props = dict(field=dict(type="string",enum=keys+["none"]),rule=dict(type="string"))
    prompt = (brief+"\nEnd of data. Choose the raw numeric input field (table.column) measuring the "
              "underlying observations most important to the requested calculation. Choose a measured "
              "quantity over a fixed parameter, never a join key. Choose none if this task only counts "
              "records or you are uncertain. Give the per-record formula and aggregation in under 45 "
              "words in rule. Think about exclusions, limits, and which rows enter the denominator. "
              "Options: "+", ".join(keys))
    raw = infer("predict-field","L3",dict(format="json",text=prompt,schema=links.format_object(props)),176)
    h = links.read_reply(raw,props)
    if h and h["field"] in keys and type(h["rule"]) is str and 0<len(h["rule"].strip())<=500 and \
            "<|" not in h["rule"] and "\x00" not in h["rule"]:
        return h
    return None


def check(cell, ws, order, name, prediction, dispatch):
    entry = ws.observations[name]
    ref = ws.available()[name]
    key = prediction["field"]
    args = (order,entry,ref,key)
    result = dispatch("perturb","L1",lambda:cell.tool("L1", PERTURB, *args),args)
    require(result["parent"]==ref and result["key"]==key, "wrong contrast")
    ws.record("contrast", ref, result)
    require(result["status"] in ("changed","unchanged"), "unresolved field contrast")
    if result["status"]=="unchanged":
        # Quarantine the input to writing only. Do not discard the original attachments,
        # rewrite the requirement or authorize a product on the basis of a contrast.
        ws.withdrawn[name] = dict(parent=ref, reason=result["status"], observation=version(result))
        return False
    return True
