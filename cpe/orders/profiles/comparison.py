"""Reconcile two named populations. Product requests determine the live branches."""
from collections import Counter
import json
import re

from ...plant import require
from .. import devices
from . import metrics
from .tabular import columns

KIND = "comparison"
SUFFIXES = {"csv"}
OPTIONS = {"差異表": "comparison.csv", "要確認一覧": "review.csv", "概況報告": "brief.txt"}
FIELDS = ["計画", "実績", "差異", "照合区分"]
RANK = "順位"


def recognize(request, files):
    if set(files) != {"plan.csv", "actual.csv"}:
        return None
    text = re.sub(r"\s", "", request).removeprefix("添付CSVから、").removesuffix("。")
    marker = "の計画実績を照合し、"
    end = "を作成してください"
    if text.count(marker) != 1 or text.count("別に") != 1 or not text.endswith(end):
        return None
    clause, labels = text[:-len(end)].split(marker)
    by, sep, column = clause.partition("別に")
    keys, names = by.split("、"), labels.split("、")
    require(sep and 1 <= len(keys) <= 2 and len(set(keys+[column])) == len(keys)+1
            and not set(keys).intersection(FIELDS+[RANK]), "invalid reconciliation keys")
    require(all(s in OPTIONS for s in names) and len(names) == len(set(names)),
            "unknown or duplicate product")
    for source in files.values():
        header = columns(source)
        require(set(keys+[column]) <= header and all("別に" not in h for h in header),
                "unbound reconciliation column")
    return dict(kind=KIND, plan="plan.csv", actual="actual.csv", groups=keys, column=column,
                products=sorted(OPTIONS[s] for s in names))


def acceptance(contract):
    return dict(groups=contract["groups"], column=contract["column"], population="union",
                aggregate="sum all rows", missing="zero with presence retained", delta="actual-plan",
                review="missing or nonzero", order="missing first, abs(delta) desc, group asc",
                brief="totals, coverage, exceptions, first review key", checks=contract["products"])


def recipes(contract):
    term = dict(op="sum", column=contract["column"])
    return {
        "plan": ("parse", [], ["@plan"]),
        "actual": ("parse", [], ["@actual"]),
        "planned": ("measure", ["plan"], ["$groups", term]),
        "observed": ("measure", ["actual"], ["$groups", term]),
        "joined": ("reconcile", ["planned", "observed"], []),
        "exceptions": ("rank", ["joined"], []),
        "comparison.csv": ("details", ["joined"], ["$groups"]),
        "review.csv": ("review", ["exceptions"], ["$groups"]),
        "brief.txt": ("brief", ["joined", "exceptions"], ["$groups", "$column"]),
    }


def reconcile(planned, observed):
    def index(parts):
        result = {tuple(key): amount for key, amount in parts}
        require(len(result) == len(parts), "duplicate group")
        return result
    left, right = index(planned), index(observed)
    rows = []
    for key in sorted(left.keys() | right.keys()):
        p, a = left.get(key, 0), right.get(key, 0)
        side = "実績のみ" if key not in left else "計画のみ" if key not in right else "両方"
        rows.append(dict(key=list(key), plan=p, actual=a, delta=a-p, side=side))
    return rows


def priority(row):
    return row["side"] == "両方", -abs(row["delta"]), row["key"]


def rank(rows):
    return sorted((r for r in rows if r["delta"] or r["side"] != "両方"), key=priority)


def cells(row):
    return row["key"] + [row[k] for k in ("plan", "actual", "delta", "side")]


def details(rows, groups):
    return devices._csv(groups + FIELDS, map(cells, rows))


def review(exceptions, groups):
    return devices._csv([RANK] + groups + FIELDS,
                        ([i]+cells(row) for i, row in enumerate(exceptions, 1)))


def brief(rows, exceptions, groups, column):
    p = sum(r["plan"] for r in rows)
    a = sum(r["actual"] for r in rows)
    counts = Counter(r["side"] for r in rows)
    item = "なし"
    if exceptions:
        top = exceptions[0]
        item = json.dumps(top["key"], ensure_ascii=False, separators=(",", ":"))
        item += f'（{top["side"]}、差異 {top["delta"]}）'
    return (f"{column}の計画実績照合\n集計単位 {'、'.join(groups)}\n"
            f"計画合計 {p}\n実績合計 {a}\n差異合計 {a-p}\n"
            f"照合対象 {len(rows)}組（両方 {counts['両方']}、計画のみ {counts['計画のみ']}、"
            f"実績のみ {counts['実績のみ']}）\n要確認 {len(exceptions)}組\n最初の確認対象 {item}\n")


TOOLS = {"parse": devices.load_table, "measure": metrics.measure, "rank": rank,
         "reconcile": reconcile, "details": details, "review": review, "brief": brief}


# Read-only context for in-process inspection, separate from tool arguments.
OBSERVE = {"joined": ["planned", "observed"], "exceptions": ["joined"]}


def local(node, result, values):
    if node in OPTIONS.values():
        require(type(result) is str and result.endswith("\n") and result.strip(), "malformed output")
    elif node == "exceptions":
        require(result == rank(values["joined"]), "exception scope or order")
    elif node == "joined":
        population = {tuple(k) for src in ("planned", "observed") for k, _ in values[src]}
        require([tuple(r["key"]) for r in result] == sorted(population)
                and all(r["actual"]-r["plan"] == r["delta"] for r in result), "incomplete join")
    else:
        require(type(result) is list and result, "empty source or population")
        if node in ("planned", "observed"):
            require(all(type(k) is list and type(v) is int and v >= 0 for k, v in result),
                    "invalid subtotal")
