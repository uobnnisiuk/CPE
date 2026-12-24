"""Observe two hypotheses on fresh inputs. Neither program is an oracle."""
from pathlib import Path
import re
import subprocess
import sys

from ..generative.worker import exact
from ..plant import Halt, decode, encode, require, version
from ..resources import Device, Need
from . import instruments as io
from .probe_worker import observed_value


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
        return "value" in observed_value(row["value"])
    if row.keys() != {"error"} or type(row["error"]) is not str:
        return False
    error = row["error"]
    return (error in ("modified input arguments", "unsupported or oversized return")
            or bool(re.fullmatch("raised [A-Za-z]{1,64}", error)))


def _run(source, spec):
    child = Path(__file__).resolve().with_name("probe_worker.py")
    run = subprocess.run([sys.executable, "-I", "-S", "-B", child], cwd="/", env={},
                         input=encode(dict(source=source, spec=spec)), close_fds=True,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3, check=True)
    return decode(run.stdout)


def _observe(source, spec):
    try:
        reply = _run(source, spec)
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
    """Publish the bounded comparison ledger only after both observations repeat."""
    out = dict(status="unavailable", original=None, alternative=None, executions=0, probes=0, trials=0,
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
    # Each invocation launches a fresh isolated interpreter. Check whole ledgers
    # before publishing even one witness, including trials after a disagreement.
    runs = []
    for source in (original, alternative, original, alternative):
        runs.append(_observe(source, spec))
        out["executions"] += 1
    for side, first, repeat in zip(("original", "alternative"), runs[:2], runs[2:]):
        # Compare complete canonical JSON, including errors, types and signed zero.
        if encode(first) != encode(repeat):
            out["errors"].append(side + " unstable observations")
        elif first[1]:
            out["errors"].append(side + " " + first[1])
    if out["errors"]:
        return out
    left, right = runs[0][0], runs[1][0]
    if original == alternative and encode(left) != encode(right):
        out["errors"].append("identical source unstable observations")
        return out
    for seq, a, b in zip(spec["probes"], left, right):
        equal = None
        if "value" in a and "value" in b:
            equal = exact(a["value"], b["value"])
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


DEVICE = Device("differential/2", Need("contrast", "sandbox", "programs+samples/1",
                                       "observation/2", "production"), frozenset({"L1"}), contrast)
