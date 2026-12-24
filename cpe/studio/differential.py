"""Observe two hypotheses on fresh inputs. Neither program is an oracle."""
import re
import subprocess

from ..generative import equipment, worker
from ..plant import Halt, require, version
from ..resources import Device, Need
from . import instruments as io


def _probes(examples, samples):
    """Vary cardinality, order, repetition and values without reading expectations."""
    seen = [case["args"][0] for case in examples]
    values = list(dict.fromkeys(x for seq in seen + samples for x in seq))
    first = values[0] if values else 0
    last = values[-1] if values else 1
    if type(first) is int:
        edges = [-1, 0, 1, -1000000, 1000000, first - 1, first + 1]
    else:
        edges = ["", " ", first.swapcase(), first.strip(), " " + first, first + " "]
    base = max(seen, key=len)
    variants = [[], [first], [first, first], [last, first], [first] * 30]
    variants.extend(samples)
    variants.extend([x] for x in edges)
    variants.extend([base[::-1], base[:-1], base[1:], (base + base)[:30],
                     [first, last, first], [last], [edges[0], first, edges[1]]])
    if not values:
        variants.extend([[""], ["a", "a"]])
    fresh = []
    for seq in variants:
        if io.sample(seq) and seq not in seen and seq not in fresh:
            fresh.append(seq.copy())
            if len(fresh) == 16:
                break
    return fresh


def _valid(row):
    if type(row) is not dict:
        return False
    if row.keys() == {"value"}:
        return "value" in worker.observed_value(row["value"])
    if row.keys() != {"error"} or type(row["error"]) is not str:
        return False
    error = row["error"]
    return (error in ("modified input arguments", "unsupported or oversized return")
            or bool(re.fullmatch("raised [A-Za-z]{1,64}", error)))


def _observe(source, spec):
    try:
        reply = equipment.inspect(source, [spec], observe=True)
        if type(reply) is dict:
            if reply.get("error") in ("invalid candidate or probe contract", "candidate resource limit"):
                return [], reply["error"]
            rows = reply.get("observations")
            if (reply.keys() == {"observations"} and type(rows) is list
                    and len(rows) == len(spec["probes"]) and all(map(_valid, rows))):
                return rows, None
    except (Halt, OSError, subprocess.SubprocessError, ValueError, RecursionError):
        pass
    return [], "worker unavailable"


def contrast(order, original, alternative, samples=None):
    """Report the first observed difference and the full bounded comparison ledger."""
    out = dict(status="unavailable", original=None, alternative=None, probes=0, trials=0,
               compared=0, witness=None, comparisons=[], errors=[])
    try:
        require(order["kind"] == io.CODE, "maintenance only")
        require(all(type(s) is str and 0 < len(s) <= 8192 for s in (original, alternative)), "source")
        out.update(original=version(original), alternative=version(alternative))
        examples = order["examples"]
        require(type(examples) is list and 1 <= len(examples) <= 5 and
                all(type(e["args"]) is list and len(e["args"]) == 1 and io.sample(e["args"][0])
                    for e in examples), "examples")
        if samples is None:
            samples = []
        require(type(samples) is list and len(samples) <= 16 and all(map(io.sample, samples)), "samples")
        spec = dict(io.signature(order), probes=_probes(examples, samples))
        version(spec)
    except (Halt, KeyError, TypeError, AttributeError, ValueError, IndexError):
        out["errors"].append("invalid differential input")
        return out
    out["probes"] = len(spec["probes"])
    left, lerr = _observe(original, spec)
    right, rerr = _observe(alternative, spec)
    if lerr or rerr:
        out["errors"] = [side + " " + why for side, why in
                         (("original", lerr), ("alternative", rerr)) if why]
        return out
    for seq, a, b in zip(spec["probes"], left, right):
        equal = None
        if "value" in a and "value" in b:
            equal = worker.exact(a["value"], b["value"])
        elif (("value" in a or a["error"].startswith("raised ")) and
              ("value" in b or b["error"].startswith("raised ")) and a != b):
            equal = False
        row = dict(input=seq, original=a, alternative=b, equal=equal)
        out["comparisons"].append(row)
        out["trials"] += 1
        if equal is not None:
            out["compared"] += 1
        if equal is False and out["witness"] is None:
            out.update(status="disagreement", witness=row)
    if out["witness"] is None and out["compared"] == out["probes"]:
        out.update(status="agreement")
    return out


DEVICE = Device("differential/1", Need("contrast", "sandbox", "programs+samples/1",
                                       "observation/1", "production"), frozenset({"L1"}), contrast)
