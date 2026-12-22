"""Qualified CPU alternatives. Use the same input validators and output codecs."""
from bisect import bisect_right
from itertools import groupby
from operator import itemgetter

from ..resources import Device, Need
from .devices import _by_id, _cell, _csv, _number, _require, MAX_ROWS


def ordered_sum(rows, group, value):
    _cell(group)
    _cell(value)
    _require(group != value and group != "total", "ambiguous column names")
    _require(type(rows) is list and len(rows) <= MAX_ROWS, "row count")
    for row in rows:
        _require(type(row) is dict and group in row and value in row, "missing column")
        _cell(row[group])
    key = itemgetter(group)
    batches = groupby(sorted(rows, key=key), key)
    return _csv((group, "total"), ((k, sum(_number(r[value]) for r in batch))
                                  for k, batch in batches))


def interval_priority(rows, high):
    _require(type(high) is int and high > 0, "invalid priority threshold")
    bands = ("NONE", "NORMAL", "HIGH")
    return [dict(r, priority=bands[bisect_right((1, high), r["unplanned_minutes"])])
            for r in _by_id(rows, classified=False)]


# Declarations are checked against dispatch requirements, not inherited from them.
ALTERNATIVES = {
    "sum": Device("ordered-sum-v1", Need("sum", "cpu", "sum/v1", "exact/v1", "production"),
                  frozenset({"L1"}), ordered_sum),
    "priority": Device("interval-priority-v1",
                       Need("priority", "cpu", "priority/v1", "exact/v1", "production"),
                       frozenset({"L1"}), interval_priority),
}
