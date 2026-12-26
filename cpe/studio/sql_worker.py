"""One disposable Linux process. No SQL or customer data evaluated before isolation."""
from collections import Counter
import math
import re
import sqlite3 as sql


FUNCTIONS = frozenset(("abs avg coalesce count ifnull instr length lower ltrim max min nullif "
                       "replace round rtrim substr substring sum total trim upper like").split())


def bag(rows):
    # Compare exported values, not incidental differences between text and integers.
    return Counter(tuple(None if x is None else str(x) for x in row) for row in rows)


def projection_changes(rows, other, width):
    """Evidence about a projection, never a claim about individual rows.

    A disappearing row cannot distinguish a literal from the value beside it.
    Keep SQL storage types and multiplicity. Ignore incidental row ordering.
    """
    if len(rows) != len(other) or not rows:
        return [None]*width
    def projected(sample, i):
        return Counter((type(r[i]), r[i]) for r in sample)
    return [projected(rows, i) != projected(other, i) for i in range(width)]


def quote(name):
    if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}", name):
        raise ValueError("invalid identifier")
    return '"' + name + '"'


def measure(tables, query, omit, trace):
    db = sql.connect(":memory:", cached_statements=0)
    try:
        db.setconfig(sql.SQLITE_DBCONFIG_DEFENSIVE, True)
        db.setconfig(sql.SQLITE_DBCONFIG_DQS_DML, False)
        db.setconfig(sql.SQLITE_DBCONFIG_TRUSTED_SCHEMA, False)
        db.execute("PRAGMA temp_store=MEMORY")
        for name, table in tables.items():
            fields = ",".join(quote(c)+" "+("INTEGER" if t == "int" else "TEXT")
                              for c, t in zip(table["columns"], table["types"], strict=True))
            db.execute(f"CREATE TABLE {quote(name)} ({fields})")
            if name != omit:
                markers = ",".join("?" for _ in table["columns"])
                db.executemany(f"INSERT INTO {quote(name)} VALUES ({markers})", table["rows"])
        db.execute("PRAGMA query_only=ON")
        for label, n in dict(ATTACHED=0, LENGTH=32768, SQL_LENGTH=3200, COLUMN=12, EXPR_DEPTH=40,
                             COMPOUND_SELECT=4, VARIABLE_NUMBER=0, VDBE_OP=8000, LIKE_PATTERN_LENGTH=100,
                             FUNCTION_ARG=10, WORKER_THREADS=0).items():
            db.setlimit(getattr(sql, "SQLITE_LIMIT_"+label), n)
        reads = set()
        remaining = 400

        def allow(code, a, b, schema, trigger):
            if trigger is None:
                if code == sql.SQLITE_SELECT or (code == sql.SQLITE_FUNCTION and b in FUNCTIONS):
                    return sql.SQLITE_OK
                if code == sql.SQLITE_READ and a in tables and schema in (None, "main"):
                    reads.add((a, b or "*"))
                    return sql.SQLITE_OK
            return sql.SQLITE_DENY

        def progress():
            nonlocal remaining
            remaining -= 1
            return remaining <= 0

        db.set_authorizer(allow)
        db.set_progress_handler(progress, 1000)
        trace["executions"] += 1
        cur = db.execute(query)
        labels = [x[0] for x in cur.description]
        rows = cur.fetchmany(17)
        if len(rows) > 16 or len(labels) > 10:
            raise ValueError("summarize to at most 16 rows and 10 columns")
        for item in labels + [x for row in rows for x in row]:
            if item is None or type(item) is int or (type(item) is float and math.isfinite(item)):
                continue
            if type(item) is not str or len(item) > 240 or not item.isprintable() or "<|" in item:
                raise ValueError("unsupported cell")
        return labels, rows, sorted(reads)
    finally:
        db.close()


def run(data):
    trace = dict(engine=sql.sqlite_version, executions=0)
    try:
        tables, query = data["tables"], data["query"].strip()
        if not re.match(r"(?i)(?:select|with)\b", query):
            raise ValueError("provide one read-only SQLite SELECT statement")
        columns, rows, reads = measure(tables, query, None, trace)
        # A trace proves access only. Remove each source in isolation and compare bags.
        changes, projections = {}, {}
        for name in sorted({t for t, _ in reads}):
            _, without, _ = measure(tables, query, name, trace)
            changes[name] = bag(rows) != bag(without)
            projections[name] = projection_changes(rows, without, len(columns))
        eligible = bool(rows and changes and all(changes.values())
                        and all(x is not None for r in rows for x in r))
        return dict(trace, status="sensitive" if eligible else "inconclusive",
                    columns=columns, rows=rows, read=reads, changed_on_removal=changes,
                    projections=projections)
    except (ValueError, sql.Error, MemoryError, OverflowError) as error:
        message = str(error)[:150].replace("<|", "")
        return dict(trace, status="invalid", reason=message or "resource limit")
