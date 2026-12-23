"""A joint release from reconciliation and resource-limited review planning."""
import json
import re

from ...plant import require
from .. import devices
from . import comparison, selection
from .tabular import COLUMN, columns

KIND = "investigation"
SUFFIXES = {"csv"}
PRODUCTS = sorted([*comparison.OPTIONS.values(), *selection.PRODUCTS])
REQUEST = (f"({COLUMN}(?:、{COLUMN})?)別に({COLUMN})の計画実績を照合し、"
           f"({COLUMN})の上限({selection.LIMITS})で調査対象の差異絶対値の合計を最大化する選定案を作成してください")


def recognize(request, files):
    if set(files) != {"plan.csv", "actual.csv", "effort.csv"}:
        return None
    text = re.sub(r"\s", "", request).removeprefix("添付CSVから、").removesuffix("。")
    match = re.fullmatch(REQUEST, text)
    if not match:
        return None
    by, column, cost, raw = match.groups()
    groups = by.split("、")
    fields = groups+[column, cost]
    require(cost not in ("照合キー", "差異絶対値") and len(set(fields)) == len(fields) and not set(groups) & set(comparison.FIELDS+[comparison.RANK])
            and all("で" not in k and "の上限" not in k for k in fields), "ambiguous investigation")
    for name, data in files.items():
        header = columns(data)
        measure = cost if name == "effort.csv" else column
        require(set(groups+[measure]) <= header and all("別に" not in k for k in header),
                "unbound investigation")
    return dict(kind=KIND, plan="plan.csv", actual="actual.csv", effort="effort.csv",
                groups=groups, column=column, cost=cost, limits=selection.limits(raw),
                products=PRODUCTS.copy())


def acceptance(contract):
    return dict(reconciliation=comparison.acceptance(dict(contract, products=sorted(comparison.OPTIONS.values()))),
                selection=selection.acceptance(dict(contract, products=selection.PRODUCTS.copy())),
                join="exactly one effort per union key", value="absolute group delta",
                key="compact UTF-8 JSON array", checks=contract["products"])


def recipes(contract, *, shared=False):
    return {
        **comparison.recipes(contract),
        "effort": ("parse", [], ["@effort"]),
        "candidates": ("bind_effort", ["joined", "effort"], ["$groups", "$cost"]),
        **selection.decisions(contract["limits"], ["照合キー", "$cost", "差異絶対値"], shared=shared),
    }


methods = selection.methods
VARIANTS = {"shared": lambda contract: recipes(contract, shared=True)}


def bind_effort(reconciled, rows, groups, cost):
    required = {tuple(r[g] for g in groups): devices._number(r[cost]) for r in rows}
    require(len(required) == len(rows) and required.keys() == {tuple(r["key"]) for r in reconciled},
            "effort must cover each reconciled key exactly once")
    return selection.population([
        [json.dumps(r["key"], ensure_ascii=False, separators=(",", ":")),
         required[tuple(r["key"])], abs(r["delta"])] for r in reconciled])


# The decision stage depends on the complete union, never the filtered review list.
TOOLS = {**comparison.TOOLS, **selection.TOOLS, "bind_effort": bind_effort}
OBSERVE = comparison.OBSERVE.copy()


def local(node, result, values):
    if node == "effort":
        require(type(result) is list and 1 <= len(result) <= 128, "invalid effort population")
    elif node == "candidates" or node.startswith("option") or node in selection.PRODUCTS:
        selection.local(node, result, values)
    else:
        comparison.local(node, result, values)
