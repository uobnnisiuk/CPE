"""Advisory choices under independent, externally specified resource ceilings."""
import re

from ...plant import require
from .. import devices
from .tabular import columns

KIND = "selection"
SUFFIXES = {"csv"}
PRODUCTS = ["choices.csv", "decision.txt", "scenarios.csv"]
COLUMN = r"[a-zA-Z_一-龥ぁ-んァ-ヶ][a-zA-Z0-9_一-龥ぁ-んァ-ヶー]{0,39}"
LIMITS = r"[1-9][0-9]{0,3}(?:、[1-9][0-9]{0,3}){0,4}"


def limits(raw):
    values = list(map(int, raw.split("、")))
    require(values == sorted(set(values)) and values[-1] <= 2000, "unordered or oversized limits")
    return values


def recognize(request, files):
    if len(files) != 1 or not next(iter(files)).lower().endswith(".csv"):
        return None
    text = re.sub(r"\s", "", request).removeprefix("添付CSVから、").removesuffix("。")
    match = re.fullmatch(f"({COLUMN})を候補に、({COLUMN})の上限({LIMITS})で"
                         f"({COLUMN})の合計を最大化する選定案を作成してください", text)
    if not match:
        return None
    key, cost, raw, score = match.groups()
    source, = files
    names = {key, cost, score}
    require(len(names) == 3 and names <= columns(files[source], COLUMN)
            and all("の上限" not in n and "で" not in n for n in names), "invalid selection columns")
    return dict(kind=KIND, csv=source, key=key, cost=cost, score=score, limits=limits(raw),
                products=PRODUCTS.copy())


def acceptance(contract):
    return dict(maximum=contract["limits"], independent=True, use_once=True,
                objective=["max value", "min consumption", "lexicographic sorted IDs"],
                advisory_only=True, checks=contract["products"])


def decisions(bounds, labels, *, shared=False):
    """Common tail for a qualified population of [identity, cost, value] triples."""
    if shared:
        plan = {"options": ("frontier", ["candidates"], ["$limits"])}
    else:
        plan = {"option"+str(cap): ("choose", ["candidates"], [cap]) for cap in bounds}
        plan["options"] = ("collect", list(plan), ["$limits"])
    plan.update({
        "choices.csv": ("choices", ["options"], []),
        "scenarios.csv": ("scenarios", ["options"], []),
        "decision.txt": ("decision", ["options", "candidates"], labels),
    })
    return plan


def recipes(contract, *, shared=False):
    return {"table": ("parse", [], ["@csv"]),
            "candidates": ("candidates", ["table"], ["$key", "$cost", "$score"]),
            **decisions(contract["limits"], ["$key", "$cost", "$score"], shared=shared)}


def methods(contract, sizes):
    caps = contract["limits"]
    order = ["shared", "base"] if len(caps) > 1 else ["base", "shared"]
    return order, dict(conditions=len(caps), separate_capacity=sum(caps), shared_capacity=max(caps))


VARIANTS = {"shared": lambda contract: recipes(contract, shared=True)}


def population(items):
    require(1 <= len(items) <= 128 and len({k for k, _, _ in items}) == len(items)
            and all(type(k) is str and k and type(c) is int and c > 0
                    and type(s) is int and s >= 0 for k, c, s in items), "invalid candidates")
    return sorted(items)


def candidates(rows, key, cost, score):
    return population([[r[key], devices._number(r[cost]), devices._number(r[score])] for r in rows])


def choose(items, bound):
    return extract(items, capacity_table(items, bound), bound)


def frontier(items, bounds):
    """One independent solution per requested capacity from a single pass."""
    table = capacity_table(items, max(bounds))
    return [extract(items, table, cap) for cap in bounds]


def extract(items, table, bound):
    return [bound, [row for i, row in enumerate(items) if table[bound][2] & (1 << i)]]


def capacity_table(items, bound):
    # State per capacity. Descending capacity prevents reuse. On a tied
    # value and cost, include the current (smallest remaining) identity.
    # Positive costs mean one tied selection cannot prefix the other.
    best = [(0, 0, 0)] * (bound + 1)
    for i in reversed(range(len(items))):
        _, cost, value = items[i]
        for room in range(bound, cost-1, -1):
            score, spent, mask = best[room-cost]
            old, used, _ = best[room]
            if score+value > old or (score+value == old and spent+cost <= used):
                best[room] = score+value, spent+cost, mask | (1 << i)
    return best


def collect(*args):
    *rows, bounds = args
    require([k for k, _ in rows] == bounds, "wrong scenario list")
    return rows


def choices(options):
    return devices._csv(["上限", "候補", "消費量", "価値"],
                        ([cap, *row] for cap, chosen in options for row in chosen))


def totals(options):
    previous = 0
    for limit, chosen in options:
        spent = sum(c for _, c, _ in chosen)
        score = sum(v for _, _, v in chosen)
        yield limit, len(chosen), spent, limit-spent, score, score-previous
        previous = score


def scenarios(options):
    return devices._csv(["上限", "選定数", "消費合計", "残枠", "価値合計", "価値増分"], totals(options))


def decision(options, items, key, cost, score):
    lines = [f"{score}の最大化案", f"候補 {key}（{len(items)}件）／制約 {cost}"]
    for cap, n, used, left, points, delta in totals(options):
        lines.append(f"上限 {cap}　選定 {n}件　消費 {used}　残枠 {left}　価値 {points}（増分 {delta}）")
    return "\n".join(lines + ["各上限は独立した提案です。", ""])


TOOLS = {"parse": devices.load_table, "candidates": candidates, "choose": choose,
         "collect": collect, "frontier": frontier,
         "choices": choices, "scenarios": scenarios, "decision": decision}


def feasible(cap, chosen):
    require(type(cap) is int and 1 <= cap <= 2000 and type(chosen) is list
            and (not chosen or population(chosen) == chosen)
            and sum(c for _, c, _ in chosen) <= cap, "infeasible choice")


def local(node, result, values):
    if node in PRODUCTS:
        require(type(result) is str and result.strip() and result.endswith("\n"), "malformed decision")
    elif node == "candidates":
        require(result == population(result), "unordered candidates")
    elif node == "options":
        caps = [cap for cap, _ in result]
        require(caps and caps == sorted(set(caps)) and all(row[-1] >= 0 for row in totals(result)),
                "condition order or value regression")
        for cap, chosen in result:
            feasible(cap, chosen)
    elif node.startswith("option"):
        cap, chosen = result
        require(node == "option"+str(cap), "wrong limit")
        feasible(cap, chosen)
    else:
        require(node == "table" and type(result) is list and result, "empty input")
