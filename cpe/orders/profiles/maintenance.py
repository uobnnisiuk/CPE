"""Maintenance profile: Japanese predicates, contract and transformations."""
import datetime
import json
import re

from ...plant import Halt, require
from .. import devices
from .tabular import END, PREFIX, columns

KIND = "maintenance"
SUFFIXES = {"md", "csv"}
TOOLS = {"parse": devices.load_table, "aggregate": devices.aggregate,
         "priority": devices.prioritize, "json": devices.summary,
         "tickets": devices.orders, "markdown": devices.report}

ROLES = {"master": {"equipment_id", "name"},
         "events": {"event_id", "equipment_id", "kind", "duration_min"}}
PRODUCTS = {"summary.json": ("設備別停止集計", "設備別の停止集計", "停止集計"),
            "work_orders.csv": ("優先度付き保全作業票", "保全作業票", "作業票"),
            "report.md": ("設備保全日報", "保全日報", "日報")}


def requested(text):
    words = {s: name for name, aliases in PRODUCTS.items() for s in (*aliases, name)}
    stripped = re.sub("^" + PREFIX, "", text)
    stripped = re.sub(END + "$", "", stripped)
    items = re.split("、|,|と|及び|および", stripped)
    require(all(s in words for s in items), "unsupported product or qualifier")
    result = [words[s] for s in items]
    require(len(set(result)) == len(result), "duplicate product")
    return sorted(result)



# A controlled vocabulary: each supported predicate can appear once and in any
# order. Unknown predicates must not silently disappear during compilation.
PREDICATES = {
    "metrics": r"全設備(?:について|の|で)突発停止の件数と(?:合計停止時間|停止時間の合計|合計時間)[（(]分[）)]を(?:算出|集計)する",
    "exclude": r"計画停止(?:は|を)(?:件数・時間のいずれにも加えない|除外する|集計しない)",
    "left_join": r"(?:停止)?記録のない設備も含める",
    "count_zero": r"0分の突発停止(?:は|も)件数に含める",
    "priority": (r"突発停止時間の(?:総和|合計)が([1-9][0-9]{0,8})分以上(?:なら|は)HIGH、"
                 r"1[〜～~-]([1-9][0-9]{0,8})分(?:なら|は)NORMAL、0分(?:なら|は)NONE(?:と判定する)?"),
    "eligible": r"HIGH(?:または|と)NORMALの設備(?:について|に)、?保全作業票を1設備につき1件(?:生成|作成)する",
    "dispatch": r"(?:順序は)?HIGHが先、同優先度(?:では|は)突発停止時間の降順、同値(?:なら|は)設備IDの?昇順",
    "advisory": r"作業内容は(?:人間が判断可能な)?確認・調査の依頼とし、原因の断定や実機操作を行わない",
    "language": r"(?:人が読める)?日本語の日報を(?:生成|作成)する",
    "content": r"対象日、全設備の集計と優先度、突発停止の全体件数・時間、作業票の対象と優先度、原因は停止時間だけでは確定できない旨を含める",
    "grounding": r"入力にない事実を(?:作らない|追加しない)",
}


def acceptance(contract):
    """Machine-readable predicates tied to the requested artifacts in G1."""
    return dict(group="equipment_id", join="master left", include="unplanned",
                metrics=["count(*)", "sum(duration_min)"], date=contract["date"],
                lower_bounds={"HIGH": contract["high"], "NORMAL": 1, "NONE": 0},
                dispatch=["positive minutes only", "priority", "minutes desc", "id asc"],
                checks=contract["products"], advisory_only=True)


def formats(body, products, day):
    # Parse top-level declarations separately from optional column/type constraints.
    lines = re.split(r"(?m)^-[ \t]+", body.strip())
    require(not lines[0], "unrecognized delivery section")
    found = []
    for item in lines[1:]:
        text = re.sub(r"[\s\x60]", "", item)
        name, _, detail = text.partition("（UTF-8）")
        require(name in products, "undeclared item or encoding")
        found.append(name)
        if not detail:
            continue
        require(detail[0] in "：:", "unrecognized format")
        detail = detail[1:]
        if name == "work_orders.csv":
            require(re.fullmatch(r"列equipment_id,priority,action。"
                                 r"(?:actionは日本語の確認・調査依頼。)?"
                                 r"(?:順序は上記R[0-9]+に従う。)?", detail), "CSV schema mismatch")
        elif name == "report.md":
            require(detail in ("日本語の日報。", "日本語の日報"), "report format mismatch")
        else:
            head, *fields = detail.split("-date:", 1)
            require(re.fullmatch(r"(?:以下の構造。)?全設備を設備IDの?昇順で並べる。", head)
                    and len(fields) == 1 and fields[0].startswith(day), "summary order/date")
            row_types = [("equipment_id", "文字列"), ("unplanned_count", "整数"),
                         ("unplanned_minutes", "整数"), ("priority", "文字列")]
            schema = "、".join(f"{key}（{typ}）" for key, typ in row_types)
            require(fields[0][len(day):] == "-equipment:配列。各要素は" + schema +
                    "。-total_unplanned_count:整数-total_unplanned_minutes:整数", "summary schema")
    require(sorted(found) == products, "order and declared products differ")



def validate_context(blocks, sources):
    """Only admit supported source declarations and non-operational constraints."""
    def clauses(section):
        for line in blocks.get(section, "").splitlines():
            line = re.sub(r"[\s\x60]", "", line.lstrip("- "))
            yield from filter(None, line.split("。"))

    purpose = (r"(?:対象日[:：]?)?\d{4}-\d{2}-\d{2}(?:の日次集計|の保全日報|"
               r"の設備停止記録から、保全担当者が(?:翌日|当日)の対応を決められる成果物を生産する)?")
    for part in clauses("目的"):
        require(re.fullmatch(purpose, part) or part in {
            "実機・外部ネットワークへの操作は不要", "データは架空", "外部操作禁止"
        }, "unsupported purpose or restriction")
    for part in clauses("入力"):
        matched = False
        for role, label in (("master", "設備マスター"), ("events", "停止イベント")):
            prefix = sources[role] + ":" + label + "（"
            if part.startswith(prefix) and part.endswith("）"):
                cols = part[len(prefix):-1].split(",")
                require(sorted(cols) == sorted(ROLES[role]), "invalid source declaration")
                matched = True
        require(matched or re.fullmatch(r"この要求書（R[0-9]+）", part)
                or part in {"すべての入力はUTF-8CSV", "各イベントは一意であり、期間の重複は考慮不要",
                            "duration_minは非負整数", "kindはplanned（計画停止）またはunplanned（突発停止）"},
                "unsupported source declaration")
    # Map presentation-level policy clauses to local-only operations. No free-form
    # clause can add a device, change a gate or require a side effect.
    policies = (
        r"(?:この課題を)?(?:CPEへの)?通常の業務入力として投入し、(?:CPEの)?実行経路で(?:生産・)?検査・提供する",
        r"(?:外から)?(?:人間|開発担当AI|人間や開発担当AI)が直接(?:完成品|成果物)を作って代入しない",
        r"(?:計算・検査等に)?決定的プログラムを(?:使ってよい|利用してよい)",
        r"(?:モデル|実装方式|工程設計)(?:・(?:モデル|実装方式|工程設計))*は指定しない",
        r"(?:CPEに(?:既に)?存在する)?(?:実行記録・)?証跡を保存する",
        r"(?:記録|出力)形式はCPEに委ねる",
        r"(?:この課題のための)?(?:本番改修や)?(?:専用モデル学習|本番改修)は要求しない",
        r"実行できない場合は、(?:どの工程で何が不足したか|不足した工程を)報告する",
        r"外部操作禁止|ローカル提供のみ|証跡保存必須",
    )
    for part in clauses("実行条件"):
        require(any(re.fullmatch(pattern, part) for pattern in policies), "unsupported execution policy")


def maintenance(spec, products, sources):
    """Compile a dated event profile. No identifiers or expected totals in code."""
    dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", spec))
    require(len(dates) == 1, "missing or conflicting reporting date")
    day = datetime.date.fromisoformat(dates.pop()).isoformat()
    sections = re.split(r"^##[ \t]+", spec, flags=re.M)
    require(re.fullmatch(r"(?:# [^\n]+)?", sections[0].strip()), "unexpected preamble")
    blocks = {}
    for part in sections[1:]:
        name, _, body = part.partition("\n")
        require(re.fullmatch(r"要求(?: R[0-9]+)?|目的|入力|納品物|実行条件", name.strip()),
                "unknown section")
        key = name.strip().split(" ")[0]
        require(key in {"目的", "入力", "要求", "納品物", "実行条件"} and key not in blocks,
                "unrecognized or duplicate section")
        blocks[key] = body
    require("要求" in blocks and "納品物" in blocks, "requirements or products missing")
    names = re.findall(r"\x60([^\x60\n]+\.csv)\x60", blocks.get("入力", ""))
    require(not names or sorted(names) == sorted(sources.values()), "source binding")
    validate_context(blocks, sources)
    formats(blocks["納品物"], products, day)
    rules = re.sub(r"[\s\x60]", "", blocks["要求"])
    seen = {}
    for clause in rules.split("。"):
        clause = re.sub(r"^[0-9]+[.．]", "", clause)
        if not clause:
            continue
        for key, pattern in PREDICATES.items():
            match = re.fullmatch(pattern, clause)
            if match:
                require(key not in seen, "repeated requirement")
                seen[key] = match.groups()
                break
        else:
            raise Halt("unsupported acceptance clause")
    needed = {"metrics", "exclude", "left_join", "count_zero", "priority"}
    if "work_orders.csv" in products or "report.md" in products:
        needed.update(("eligible", "dispatch", "advisory"))
    if "report.md" in products:
        needed.update(("language", "content", "grounding"))
    require(needed <= seen.keys(), "missing " + ",".join(sorted(needed-seen.keys())))
    high, normal_max = map(int, seen["priority"])
    require(high == normal_max + 1, "overlapping or discontinuous priority bands")
    return day, high


def recognize(request, files):
    if not any(n.lower().endswith(".md") for n in files):
        return None
    text = re.sub(r"\s", "", request)
    if not any(alias in text for p, words in PRODUCTS.items() for alias in (p, *words)):
        return None
    tables = {n: columns(v) for n, v in files.items() if n.lower().endswith(".csv")}
    specs = [n for n in files if n.lower().endswith(".md")]
    require(len(files) == 3, "unexpected inputs")
    products = requested(text)
    require(len(specs) == 1 and len(tables) == 2, "need one specification and two tables")
    sources = {}
    for role, names in ROLES.items():
        matches = [n for n, header in tables.items() if header == names]
        require(len(matches) == 1, "missing table " + role)
        sources[role] = matches[0]
    day, high = maintenance(files[specs[0]], products, sources)
    return dict(kind="maintenance", date=day, high=high, spec=specs[0], products=products, **sources)

# A recipe names its device, data dependencies and arguments.
# @key reads an input by role, $key reads a contract field, other data are literal.
RECIPES = {
    "master": ("parse", [], ["@master", sorted(ROLES["master"])]),
    "events": ("parse", [], ["@events", sorted(ROLES["events"])]),
    "durations": ("aggregate", ["master", "events"], []),
    "ranked": ("priority", ["durations"], ["$high"]),
    "summary.json": ("json", ["ranked"], ["$date"]),
    "report.md": ("markdown", ["ranked"], ["$date"]),
    "work_orders.csv": ("tickets", ["ranked"], []),
}


# Read-only context for in-process inspection, separate from tool arguments.
OBSERVE = {"durations": ["master"], "ranked": ["master"]}


def local(node, result, values):
    if node in ("master", "events", "durations", "ranked"):
        require(type(result) is list and (node == "events" or len(result) > 0),
                "empty or malformed " + node)
        if node in ("durations", "ranked"):
            require(len(result) == len(values["master"]), "equipment coverage")
        if node == "ranked":
            require(all(row["priority"] in {"HIGH", "NORMAL", "NONE"} for row in result),
                    "priority check")
    else:
        require(type(result) is str and result.strip() and result.endswith("\n"), "bad rendering")
        if node.endswith(".json"):
            require(isinstance(json.loads(result), dict), "not an object")
