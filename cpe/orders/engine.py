"""Composition of reviewed L0 devices and replaceable order controls."""
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import time
from typing import Callable

from ..equipment import XRI, core_devices
from ..plant import MAX_CALLS, decode, encode, require, version
from ..resources import Bank, Device, Need
from .alternatives import ALTERNATIVES
from .catalog import FAMILIES
from .planning import graph, plan
from .supervisor import supervise
from .harness import propose

INSPECTOR = Path(__file__).with_name("inspector.py")
PROPERTIES = INSPECTOR.with_name("properties.py")


def run_isolated(script, envelope):
    proc = subprocess.run([sys.executable, "-I", "-B", str(script)],
                          input=encode(envelope), capture_output=True,
                          check=True, timeout=5, env={})
    return decode(proc.stdout)


def independent(envelope):
    return run_isolated(INSPECTOR, envelope)


def predicates(envelope):
    return run_isolated(PROPERTIES, envelope)


# Neither profiles nor submitted files can register an inspection operation.
TOOLS = {"verify": ("QA", independent), "properties": ("QA", predicates)}
for family in FAMILIES.values():
    for name, fn in family.TOOLS.items():
        if name in TOOLS and TOOLS[name] != ("L1", fn):
            raise ValueError("device collision: " + name)
        TOOLS[name] = ("L1", fn)


def need(op):
    if op in ("verify", "properties"):
        return Need(op, "inspector", "envelope->verdict/v1",
                    "source/v1" if op == "verify" else "predicates/v1", "independent")
    return Need(op, "cpu", op + "/v1", "exact/v1", "production")


def install(corpus, offline):
    devices = core_devices(corpus, indexed=True)
    for op, (role, fn) in TOOLS.items():
        devices.append(Device(op+"-v1", need(op), frozenset({role}), fn))
    for op, device in ALTERNATIVES.items():
        require(op in TOOLS and TOOLS[op][0] == "L1" and device.spec.operation == op,
                "invalid alternative registration")
        devices.append(device)
    return Bank(devices, offline)


@dataclass(frozen=True)
class Controls:
    """Trusted composition options, never parsed from a customer attachment."""
    design: Callable = graph
    choose_ready: Callable = min
    agent: Callable = propose
    offline: frozenset[str] = frozenset()


class OrderXRI(XRI):
    def choices(self, role, op):
        require(op in TOOLS and role == TOOLS[op][0], "equipment permission")
        return self.bank.eligible(need(op), role, MAX_CALLS - self.guard.calls)

    def perform(self, role, op, node, *args, selected=None):
        require(op in TOOLS and role == TOOLS[op][0], "equipment permission")
        device = self.bank.allocate(self.guard, need(op), role, selected)
        started = time.monotonic_ns()
        info = dict(node=node, device=device.identity, call=self.guard.calls,
                    input=version(args), state="error")
        try:
            value = device.run(*args)
            require(version(args) == info["input"], "equipment modified input")
            info.update(output=version(value), state="ok")
            return value
        finally:
            self.guard.db.send("observation", "XRI", role, op,
                               elapsed_ns=time.monotonic_ns()-started, **info)
