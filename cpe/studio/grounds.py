"""Evidence retrieval in a private in-memory index. Derived facts never assert entailment."""
from contextlib import closing
from decimal import Decimal
import re
import sqlite3

from ..plant import require, version
from ..resources import Device, Need
import csv as csv_module
import io


def search(order, query):
    """Untrusted text is bound data only. Each hit retains its source and offset."""
    require(type(query) is str and len(query) <= 16000, "search limit")
    terms = list(dict.fromkeys(re.findall(r"[a-z0-9]{3,32}", query.lower())))[:48]
    rows = []
    for name, text in sorted(order["files"].items()):
        if name.endswith(".md"):
            for match in re.finditer(r"[^\n]+?(?:[.!?]+(?=\s|$)|(?=\n|$))", text):
                start = match.start()
                if len(match.group()) <= 420:
                    rows.append((name, start, match.group()))
    hits = []
    if terms and rows:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("CREATE VIRTUAL TABLE passages USING fts5(src UNINDEXED,pos UNINDEXED,words)")
            db.executemany("INSERT INTO passages VALUES(?,?,?)", rows)
            match = " OR ".join('"'+w+'"' for w in terms)
            for name, start, excerpt in db.execute(
                    "SELECT src,pos,words FROM passages WHERE passages MATCH ? "
                    "ORDER BY bm25(passages),rowid LIMIT 5", (match,)):
                text = order["files"][name]
                require(text[start:start+len(excerpt)] == excerpt, "broken quote")
                hits.append(dict(file=name, offset=start, quote=excerpt, source=version(text)))
    return dict(scope="lexical matches only, check original conditions", hits=hits,
                engine="fts5/"+sqlite3.sqlite_version)


def axis(csv, claim):
    """Locate alternative referents of a number. A difference in incompatible units is meaningless."""
    names, *rows = csv_module.reader(io.StringIO(csv, newline=""), strict=True)
    require(1 <= len(rows) <= 16 and 1 <= len(names) <= 10 and
            all(len(r)==len(names) for r in rows), "table shape")
    seen = {Decimal(x) for x in re.findall(
        r"(?<![\w.])-?\d{1,19}(?:\.\d{1,6})?(?!\w|\.\d)", claim)}
    cells = [(i,j,Decimal(x)) for i,r in enumerate(rows) for j,x in enumerate(r)
             if re.fullmatch(r"-?\d{1,18}(?:\.\d{1,6})?", x)]
    def cell(i,j):
        return f"row {i+1} ({rows[i][0][:56]}) {names[j][:60]} = {rows[i][j]}"
    matched, alternatives = [], []
    for i,j,x in cells:
        for a,b,y in cells:
            if (i==a)==(j==b) or x<=y:
                continue
            delta = format((x-y).normalize(),"f")
            row = dict(axis="different subjects, same column" if j==b else "same row, different measures",
                       left=cell(i,j), right=cell(a,b), difference=delta)
            if x-y in seen:
                matched.append(row)
            elif i==a:
                alternatives.append(row)
    return dict(scope="arithmetic only, labels may be ambiguous and units may differ",
                reported_differences=matched[:12], other_within_row=alternatives[:12],
                excluded=max(0,len(matched)-12)+max(0,len(alternatives)-12), source=version(csv))


INDEX = Device("passages/2", Need("retrieve","fts5","documents/1","source-offset/1","production"),
               frozenset({"L1"}), search)
AXES = Device("axes/1", Need("contrast","cell-pairs","csv-report/1","operands/1","production"),
              frozenset({"L1"}), axis)
