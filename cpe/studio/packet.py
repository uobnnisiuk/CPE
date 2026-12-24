"""Canonical investigation products and independent checks on the delivered bytes."""
import csv
import io
import math
import re
import unicodedata

from ..plant import Halt, decode, encode, require


_MARKUP = re.compile(
    r"[^ -~\n‘’“”–—…]|[<>\[\]\\`*]|~~|__|\b_\w+_\b|^ *(?:#|[-+] |\d+[.)] |[-=]{3})"
    r"|://|\b(?:https?:|www\.|mailto:|javascript:|data:|file:)|\b[a-z0-9-]+\.[a-z]{2,}\b"
    r"|&(?:#\d+|#x[0-9a-f]+|[a-z]+);", re.I | re.M)
_NEGATIVE = re.compile(r"-(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?")


def make(report: str, columns: list[str], rows: list[list[str | int | float]]) -> str:
    """Serialize the supplied values without repairing content or shape errors."""
    require(type(report) is str and type(columns) is list and type(rows) is list
            and all(type(h) is str for h in columns)
            and all(type(r) is list and all(type(c) in (str, int) or
                    (type(c) is float and math.isfinite(c)) for c in r) for r in rows),
            "invalid packet values")
    table = io.StringIO(newline="")
    writer = csv.writer(table, lineterminator="\n")
    try:
        writer.writerow(columns)
        writer.writerows(rows)
        return encode({"report.txt": report, "table.csv": table.getvalue()}).decode()
    except (ValueError, csv.Error):
        raise Halt("invalid packet encoding") from None


def _safe(cell):
    if len(cell) > 240 or not cell.isprintable():
        return False
    value = unicodedata.normalize("NFKC", cell).strip()
    return not value.startswith(("=", "@", "+", "-")) or bool(_NEGATIVE.fullmatch(value))


def check(product: str) -> dict:
    """Count the report and complete records. Never echo untrusted content."""
    checked = 0

    def fail(reason):
        return dict(verdict="Fail", checked=checked, errors=[reason])

    try:
        if type(product) is not str or len(product) > 16000 or len(product.encode()) > 16000:
            return fail("expected a packet up to 16000 bytes")
        files = decode(product.encode())
        if (type(files) is not dict or files.keys() != {"report.txt", "table.csv"}
                or not all(type(v) is str for v in files.values())):
            return fail("expected only report.txt and table.csv as text")
        report, table = files["report.txt"], files["table.csv"]
        if not 40 <= len(report.split()) <= 160 or not re.search("[a-zA-Z]", report):
            return fail("expected 40 to 160 words of English prose")
        if _MARKUP.search(report):
            return fail("plain report required without links or markup")
        checked += 1
        rows = list(csv.reader(io.StringIO(table, newline=""), strict=True))
        if not 2 <= len(rows) <= 17:
            return fail("expected a header and 1 to 16 records")
        columns = rows.pop(0)
        names = {h.strip().casefold() for h in columns}
        if not 1 <= len(columns) <= 10 or "" in names or len(names) != len(columns):
            return fail("expected 1 to 10 unique nonempty headers")
        if not all(map(_safe, columns)):
            return fail("unsafe or oversized header")
        for row in rows:
            if len(row) != len(columns) or not any(c.strip() for c in row):
                return fail("blank record or wrong column count")
            if not all(map(_safe, row)):
                return fail("unsafe or oversized cell")
            checked += 1
        if make(report, columns, rows) != product:
            return fail("noncanonical packet or CSV")
    except (Halt, ValueError, RecursionError, csv.Error):
        return fail("invalid packet or CSV")
    return dict(verdict="Pass", checked=checked, errors=[])
