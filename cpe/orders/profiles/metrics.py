"""Compile a bounded Japanese grouped query into independently checked reductions."""
import re

from ...plant import require
from .. import devices
from .tabular import columns

KIND = "metrics"
SUFFIXES = {"csv"}
LABELS = {"count": "件数", "distinct": "の種類数", "sum": "の合計",
          "max": "の最大値", "min": "の最小値", "ties": "の最大値の件数"}


def recognize(request, files):
    if len(files) != 1 or not next(iter(files)).lower().endswith(".csv"):
        return None
    text = re.sub(r"\s", "", request).removeprefix("添付CSVから、").removesuffix("。")
    end = "を集計してください"
    if text.count("別に") != 1 or not text.endswith(end):
        return None
    keys, fields = text[:-len(end)].split("別に")
    groups, labels = keys.split("、"), fields.split("、")
    if len(groups) == len(labels) == 1 and labels[0].endswith("の合計"):
        return None  # existing single-sum contract
    require(1 <= len(groups) <= 2 and 1 <= len(labels) <= 8 and
            len(set(groups+labels)) == len(groups)+len(labels), "ambiguous report")
    name, = files
    names = columns(files[name])
    require(set(groups) <= names and all("別に" not in s for s in names),
            "invalid group or reserved separator")
    terms = []
    for label in labels:
        choices = [dict(op=op, column=label.removesuffix(suffix))
                   for op, suffix in LABELS.items() if label.endswith(suffix)
                   and (label == suffix if op == "count" else label.removesuffix(suffix) in names)]
        require(len(choices) == 1, "unbound measure")
        terms.append(choices[0])
    return dict(kind=KIND, csv=name, groups=groups, metrics=terms, products=["metrics.csv"])


def header(keys, terms):
    return keys + [t["column"] + LABELS[t["op"]] for t in terms]


def acceptance(contract):
    return dict(schema=header(contract["groups"], contract["metrics"]),
                order="group tuple, ascending text", population="all rows",
                distinct="exact text", amounts="unsigned integer", ties="all maxima")


def recipes(contract):
    plan = {"table": ("parse", [], ["@csv"])}
    nodes = []
    for i, term in enumerate(contract["metrics"]):
        name = "measure" + str(i)
        plan[name] = ("measure", ["table"], ["$groups", term])
        nodes.append(name)
    plan["metrics.csv"] = ("combine", nodes, ["$groups", "$metrics"])
    return plan


def methods(contract, sizes):
    # Charged proxy for repeatedly serializing the same input into separate jobs.
    repeats = len(contract["metrics"]) - 1
    extra = sizes[contract["csv"]] * repeats
    return (["shared", "base"] if extra >= 8192 else ["base", "shared"],
            dict(extra_source_bytes=extra, threshold=8192))


def shared(contract):
    # Bind every requested reduction, in order, to one shared partition.
    return {
        "table": ("parse", [], ["@csv"]),
        "measures": ("reduce", ["table"], ["$groups", contract["metrics"]]),
        "metrics.csv": ("render", ["measures"], ["$groups", "$metrics"]),
    }


def aggregate(rows, groups, terms):
    buckets = {}
    for row in rows:
        key = tuple(row[k] for k in groups)
        buckets.setdefault(key, []).append(row)
    return [[list(key), [reduce_rows(buckets[key], term) for term in terms]]
            for key in sorted(buckets)]


def measure(rows, groups, term):
    buckets = {}
    for row in rows:
        key = tuple(row[k] for k in groups)
        buckets.setdefault(key, []).append(row)
    return [[list(key), reduce_rows(buckets[key], term)] for key in sorted(buckets)]


def reduce_rows(rows, term):
    op = term["op"]
    if op == "count":
        return len(rows)
    values = [row[term["column"]] for row in rows]
    if op == "distinct":
        return len(set(values))
    numbers = [devices._number(v) for v in values]
    if op == "ties":
        return numbers.count(max(numbers))
    return {"min": min, "max": max, "sum": sum}[op](numbers)


def combine(*args):
    *parts, groups, terms = args
    require(len(parts) == len(terms), "incomplete measures")
    records = []
    for cells in zip(*parts, strict=True):
        key = cells[0][0]
        require(all(k == key for k, v in cells), "misaligned keys")
        records.append(key + [v for k, v in cells])
    return devices._csv(header(groups, terms), records)


def render(parts, groups, terms):
    require(all(len(key) == len(groups) and len(values) == len(terms)
                for key, values in parts), "misaligned measures")
    return devices._csv(header(groups, terms), (key + values for key, values in parts))


VARIANTS = {"shared": shared}
TOOLS = {"parse": devices.load_table, "measure": measure, "combine": combine,
         "reduce": aggregate, "render": render}


def local(node, result, values):
    if node == "metrics.csv":
        require(type(result) is str and result.endswith("\n"), "malformed report")
    else:
        require(type(result) is list and result, "empty table")
        if node == "measures":
            require(all(type(key) is list and type(row) is list and row and
                        all(type(v) is int and v >= 0 for v in row)
                        for key, row in result), "invalid shared measure")
        elif node != "table":
            require(all(type(key) is list and type(value) is int and value >= 0
                        for key, value in result), "invalid measure")
