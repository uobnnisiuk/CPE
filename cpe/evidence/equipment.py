"""Existing XRI and inference budget with narrow document equipment."""
from dataclasses import replace
import subprocess
import sys
import time

from ..generative.equipment import Meter, LIMITS
from ..orders.engine import run_isolated
from ..plant import HERE, MAX_CALLS, decode, encode, require, version
from ..resources import Device, Need
from . import documents

ROOT = HERE/"evidence"
PERMISSIONS = dict(rank="L3", bind="L1", read="L1", join="L1", render="L1", register="L1",
                   verify="QA", properties="QA")


def need(op):
    return Need(op, "document", op+"/1", "evidence/1",
                "independent" if PERMISSIONS[op] == "QA" else "production")


def bind(slots, ranking):
    return {k: ranking[int(k[1:])-1]["pick"] for k in slots}


def review(approval, payload):
    path, sha, key = approval
    proc = subprocess.run([sys.executable, "-I", "-B", str(ROOT/"reviewer.py"), str(path), sha, key],
                          input=encode(payload), timeout=5, capture_output=True, check=True, env={})
    return decode(proc.stdout)


class Cell(Meter):
    def __init__(self, guard, model, approval):
        super().__init__(guard, model, 71)
        # No software execution devices. Only L1 may use the reader.
        generation = self.bank.items[model.profile["id"]]
        self.bank.items = {generation.identity: replace(generation, roles=frozenset({"L1"}))}
        functions = dict(rank=documents.rank, bind=bind, read=self.select,
                         join=documents.join, render=documents.render, register=documents.register,
                         verify=lambda data: run_isolated(ROOT/"inspector.py", data),
                         properties=lambda data: review(approval, data))
        for op, fn in functions.items():
            key = "evidence-"+op+"-v1"
            self.bank.items[key] = Device(key, need(op), frozenset({PERMISSIONS[op]}), fn, capacity=1)

    def choices(self, role, op):
        require(PERMISSIONS.get(op) == role, "equipment permission")
        return self.bank.eligible(need(op), role, MAX_CALLS-self.guard.calls)

    def select(self, *arguments):
        *bound, slots, order = arguments
        used = {ref for item in bound for ref in item.values()}
        ids = [s["id"] for s in order["sources"] if s["id"] not in used]
        request = documents.prompt(order, slots, ids)
        raw = self.complete("L1", "consult", request, 144)
        reply = decode(raw.encode())
        require(type(reply) is dict and reply.keys() == set(slots)
                and all(v in ids for v in reply.values()), "outside work contract")
        return reply

    def perform(self, role, op, node, *args, selected=None):
        require(self.choices(role, op), "device refused")
        if role == "QA":
            require(self.totals["tools"] < LIMITS["tools"] and self.remaining() > 5, "inspection budget")
            self.totals["tools"] += 1
        device = self.bank.allocate(self.guard, need(op), role, selected)
        before = time.monotonic_ns()
        info = dict(node=node, device=device.identity, input=version(args), state="error",
                    call=self.guard.calls)
        try:
            result = device.run(*args)
            self.guard.check()
            require(info["input"] == version(args), "equipment modified input")
            if op == "properties":
                supported = result.pop("supported")
                require(type(supported) is list and len(supported) == len(args[0]["files"]["sections"])
                        and all(type(v) is bool for v in supported)
                        and all(supported) == (result["verdict"] == "Pass"), "review mismatch")
                # A terminal observation, never a new model input.
                info.update(hits=sum(supported))
            info.update(output=version(result), state="ok")
            return result
        finally:
            elapsed = time.monotonic_ns()-before
            if role == "QA":
                self.totals["test_ns"] += elapsed
            self.log.send("observation", "XRI", role, op, elapsed_ns=elapsed, **info)
