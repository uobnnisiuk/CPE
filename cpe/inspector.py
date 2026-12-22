"""Read one inspection request from stdin. No production imports or repair path."""

import json
import re
import sys

TEAMS = ("control", "quality", "release")


def fields(obj, *keys):
    return isinstance(obj, dict) and obj.keys() == set(keys)


def text(value):
    return (isinstance(value, str) and 1 <= len(value) <= 200
            and value.isprintable() and bool(value.strip()))


def valid_ticket(row):
    return (fields(row, "id", "title", "detail", "minutes")
            and isinstance(row["id"], str) and re.fullmatch(r"[A-Z][0-9]{2}", row["id"])
            and text(row["title"]) and text(row["detail"])
            and type(row["minutes"]) is int and 1 <= row["minutes"] <= 480)


def reference(order, gold):
    if not (fields(order, "batch", "tickets")
            and isinstance(order["batch"], str)
            and re.fullmatch(r"[a-z][a-z0-9-]{0,31}", order["batch"])
            and isinstance(order["tickets"], list) and 1 <= len(order["tickets"]) <= 50
            and all(valid_ticket(t) for t in order["tickets"])):
        raise ValueError("order")
    by_id = {t["id"]: t for t in order["tickets"]}
    if len(by_id) != len(order["tickets"]):
        raise ValueError("duplicate order id")
    if not (isinstance(gold, dict) and by_id.keys() == gold.keys()
            and all(team in TEAMS for team in gold.values())):
        raise ValueError("gold")
    return by_id


def inspect(order, product, gold):
    """Validate invariants over the submitted sequence, without rebuilding it."""
    try:
        source = reference(order, gold)
    except ValueError as e:
        return dict(verdict="Inconclusive", errors=[str(e)], checked=0)

    if not (fields(product, "batch", "queues") and product["batch"] == order["batch"]
            and isinstance(product["queues"], list) and len(product["queues"]) == 3):
        return dict(verdict="Fail", errors=["product header"], checked=0)

    errors = []
    seen = set()
    checked = 0
    for team, queue in zip(TEAMS, product["queues"], strict=True):
        if not (fields(queue, "team", "minutes", "tickets") and queue["team"] == team
                and isinstance(queue["tickets"], list)
                and len(queue["tickets"]) <= len(source)):
            errors.append("queue schema or position")
            continue
        total = 0
        previous = None
        for row in queue["tickets"]:
            if not valid_ticket(row):
                errors.append("ticket schema")
                continue
            checked += 1
            key, minutes = row["id"], row["minutes"]
            if key in seen:
                errors.append("duplicate " + key)
            seen.add(key)
            if row != source.get(key):
                errors.append("content " + key)
            if gold.get(key) != team:
                errors.append("assignment " + key)
            if previous is not None:
                last_minutes, last_key = previous
                if minutes > last_minutes or (minutes == last_minutes and key <= last_key):
                    errors.append("sequence " + key)
            previous = minutes, key
            total += minutes
        if type(queue["minutes"]) is not int or total != queue["minutes"]:
            errors.append("minutes " + team)
    if seen != source.keys():
        errors.append("coverage")
    return dict(verdict="Fail" if errors else "Pass", errors=errors, checked=checked)


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def main():
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8"),
                             object_pairs_hook=unique_object)
        if not fields(request, "order", "product", "gold"):
            raise ValueError("envelope")
        result = inspect(**request)
    except (ValueError, RecursionError):
        result = dict(verdict="Inconclusive", errors=["invalid request"], checked=0)
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
