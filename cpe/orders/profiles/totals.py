"""Domain-independent exact grouping, used for expense totals."""
import re

from ...plant import require
from .. import devices
from .tabular import COLUMN, END, PREFIX, columns

KIND = "group_sum"
SUFFIXES = {"csv"}
TOOLS = {"parse": devices.load_table, "sum": devices.group_sum}
RECIPES = {
    "table": ("parse", [], ["@csv"]),
    "totals.csv": ("sum", ["table"], ["$group", "$value"]),
}


def recognize(request, files):
    if len(files) != 1 or not next(iter(files)).lower().endswith(".csv"):
        return None
    text = re.sub(r"\s", "", request)
    filename, = files
    m = re.fullmatch(PREFIX + f"({COLUMN}?)" + r"(?:別|ごと)に" + f"({COLUMN}?)"
                     + r"(?:の|を)?合計(?:を?CSVで|してCSVで|をCSVに)?" + END, text)
    if m is None:
        return None
    names = columns(files[filename])
    group, value = m.groups()
    require(group != value and group != "total" and {group, value} <= names, "unbound column")
    return dict(kind="group_sum", csv=filename, group=group, value=value,
                products=["totals.csv"])


def acceptance(contract):
    return dict(group=contract["group"], sum=contract["value"], order="group asc",
                schema=[contract["group"], "total"], checks=["coverage", "exact sum"])


def local(node, result, values):
    if node == "table":
        require(type(result) is list and result, "empty table")
    else:
        require(type(result) is str and result.endswith("\n"), "malformed table")
