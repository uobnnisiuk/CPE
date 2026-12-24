"""One review of identical claims. Approval and release remain per order."""
from collections import Counter
from math import isfinite
import re
from unicodedata import normalize

from cpe.evidence.documents import validate
from cpe.plant import Halt, require, version


_MEMBER = ("id", "rev", "pin", "until")
_ORDER = ("title", "request", "sources", "sections")
# These references can change meaning on renumbering or reordering. Keep the
# individual cards available. Normalization is for exclusion only.
_RELATIVE = re.compile(
    r"冒頭|先頭|末尾|最後尾|最終項|最終行|文末|巻末|直前|直後|文頭|先出|後出|一番目|二番目|"
    r"上記|下記|前述|後述|上述|同上|同前|前者|後者|前掲|先述|先ほど|それ|これ|その(?!まま)|"
    r"(?:この|あの|同じ|(?<!名)前の|次の|先の|上の|下の|最初の|最後の|直前|直後|前|次|当該)"
    r"(?:設?問|項|節|章|欄|段|表|資料|原文|出典|回答|引用|例|文|箇所|もの)|"
    r"(?:第|問|出典|資料|原文|引用|#|\[)\s*[0-9一二三四五六七八九十]+|[0-9一二三四五六七八九十]+(?:番|つ|件|行)目|"
    r"(?<![a-z])(?:s|q|source|section|question|item|ref(?:erence)?)[\s.#:_-]*[0-9]|"
    r"\b(?:above|below|previous|preceding|following|former|latter|first|second|last|next|third|final (?:item|source|section)|that|those)\b",
    re.IGNORECASE)


def _eligible(card):
    if card.keys() != {*_MEMBER, *_ORDER, "offers", "fixed"} or card["fixed"] != {}:
        return False
    try:
        validate({k: card[k] for k in _ORDER})
    except Halt:
        return False
    rows = card["offers"]
    if not (type(card["rev"]) is int and card["rev"] > 0 and type(card["pin"]) is str
            and re.fullmatch("[a-f0-9]{64}", card["pin"])
            and type(card["until"]) in (int, float) and isfinite(card["until"]) and card["until"] > 0
            and type(rows) is list and len(rows) == len(card["sections"])
            and all(type(r) is list and 1 <= len(r) <= 3 for r in rows)):
        return False
    refs = [ref for row in rows for ref in row]
    if not (all(type(r) is str for r in refs) and len(set(refs)) == len(refs)
            and set(refs) <= {s["id"] for s in card["sources"]}):
        return False
    fields = [card["title"], card["request"]]
    for row in card["sections"] + card["sources"]:
        fields.extend(v for k, v in row.items() if k != "id")
    return not any(_RELATIVE.search(normalize("NFKC", v)) for v in fields)


def _pair(a, b):
    ids = {(s["origin"], s["text"]): s["id"] for s in a["sources"]}
    if (a["title"] != b["title"] or a["request"] != b["request"]
            or ids.keys() != {(s["origin"], s["text"]) for s in b["sources"]}):
        return 0, None
    checks, predecessors = {}, {}
    for order, card in enumerate((a, b), 1):
        remap = {s["id"]: ids[s["origin"], s["text"]] for s in card["sources"]}
        for section, (q, row) in enumerate(zip(card["sections"], card["offers"], strict=True), 1):
            previous = None
            for ref in row:
                key = (q["heading"], q["question"], remap[ref])
                check = checks.setdefault(key, dict(**q, source=remap[ref], uses=[]))
                check["uses"].append(dict(order=order, section=section, source=ref))
                if previous:
                    predecessors.setdefault(key, set()).add(previous)
                previous = key
    saved = sum(len(r["uses"]) == 2 for r in checks.values())
    if not saved:
        return 0, None
    # Keep each section's candidate rank in both orders. Reject conflicting ranks.
    ordered = []
    while checks:
        ready = next((k for k in checks if not predecessors.get(k, set()).intersection(checks)), None)
        if ready is None:
            return 0, None
        ordered.append(checks.pop(ready))
    members = [{k: c[k] for k in _MEMBER} for c in (a, b)]
    body = dict(members=members, title=a["title"], request=a["request"],
                sources=[dict(s) for s in a["sources"]], checks=ordered)
    return saved, dict(body, pin=version(body))


def cards(cases):
    """Greedy by deadline, then ID. The service checks liveness under its journal lock."""
    counts = Counter(c["id"] for _, c in cases)
    queue = sorted(((p, c) for p, c in cases if counts[c["id"]] == 1 and type(p) is str and p
                    and _eligible(c)), key=lambda pair: (pair[1]["until"], pair[1]["id"]))
    result, used = [], set()
    for i, (principal, a) in enumerate(queue):
        if a["id"] in used:
            continue
        best, batch = 0, None
        for other, b in queue[i+1:]:
            if other == principal and b["id"] not in used:
                saved, candidate = _pair(a, b)
                if saved > best:
                    best, batch = saved, candidate
        if batch:
            result.append(batch)
            used.update(m["id"] for m in batch["members"])
    return result


def expand(batch, flags):
    """The caller recomputes the exact batch from live, authorized cards before use."""
    require(type(batch) is dict and batch.get("pin") == version({k: v for k, v in batch.items() if k != "pin"})
            and type(flags) is list and len(flags) == len(batch["checks"]) > 0
            and all(type(v) is bool for v in flags), "共同審査の版または判定が不正です")
    orders = [{}, {}]
    for check, vote in zip(batch["checks"], flags, strict=True):
        for use in check["uses"]:
            rows = orders[use["order"]-1]
            rows.setdefault(use["section"], []).append(vote)
    return [[rows[i] for i in range(1, len(rows)+1)] for rows in orders]
