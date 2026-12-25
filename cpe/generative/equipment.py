"""Shared inference meter and unprivileged public test tool for both arms."""
from http.client import HTTPException
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from ..equipment import XRI
from ..plant import Halt, decode, encode, require, version
from ..resources import Bank, Device, Need

WORKER = Path(__file__).with_name("worker.py")
LIMITS = dict(seconds=100, calls=6, tokens=10000, output=1800, tools=10, context=4096)
INFER = Need("generate", "llm", "instruction->candidate/v1", "pilot/v1", "production")
TEST = Need("test", "sandbox", "module+examples->checks/v1", "strict/v1", "local")
QA = Need("inspect-code", "sandbox", "module+examples->checks/v1", "strict/v1", "independent")


def inspect(source, functions, *, observe=False, external=False, linked=False):
    with tempfile.TemporaryDirectory() as temp:
        run = subprocess.run([sys.executable, "-I", "-B", WORKER], cwd=temp, env={},
                             input=encode(dict(source=source, functions=functions, observe=observe,
                                               external=external, linked=linked)),
                             capture_output=True, timeout=5, check=True)
    return decode(run.stdout)


def passes(result, functions):
    return (type(result) is dict and result.keys() == {"verdict", "errors", "checked"}
            and result["verdict"] == "Pass" and result["errors"] == []
            and type(result["checked"]) is int
            and result["checked"] == sum(len(f["tests"]) for f in functions) > 0)


def diagnose(source, functions):
    return inspect(source, functions, observe=True)


def public_api(source, functions):
    return inspect(source, functions, external=True)


def install(model, loop="e4", external=False):
    require(loop in ("e4", "e5"), "unknown repair control")
    local = Device("public-check-v1", TEST, frozenset({"L1"}), inspect)
    if loop == "e5":
        local = Device("public-vector-v2", TEST, frozenset({"L1"}), diagnose)
    inspector = Device("isolated-api-v1", QA, frozenset({"QA"}), public_api) if external else (
        Device("isolated-qa-v1", QA, frozenset({"QA"}), inspect))
    return Bank([Device(model.profile["id"], INFER, frozenset({"L1", "L3"}),
                        model.generate, capacity=LIMITS["calls"]),
                 local, inspector])


class Meter(XRI):
    # Trusted installation defaults. A client request cannot set equipment limits.
    inference_limits = LIMITS
    call_timeout = 40
    plan_ceiling = 2

    def __init__(self, guard, model, seed, loop="e4", external=False):
        super().__init__(guard, install(model, loop, external))
        self.loop = loop
        self.model = model
        self.log = guard.db
        self.seed = seed
        self.totals = dict(calls=0, input_tokens=0, output_tokens=0, tools=0, repairs=0,
                           recoveries=0, inference_ns=0, test_ns=0, plan_calls=0, plan_ok=False,
                           reused=0, rejected=0, intervention=0)

    def remaining(self):
        left = self.guard.deadline - time.monotonic()
        if left <= 0:
            raise Halt("time budget", "Exhausted")
        return left

    def complete(self, role, node, message, maximum):
        # Only L1's standard generation request may use the long allocation.
        timeout = self.call_timeout
        limits = self.inference_limits
        if role == "L1" and maximum == 520 and "service" in self.model.profile:
            from .llama import approved
            policy = approved(self.model.profile)["service"]
            maximum, timeout = policy["generation"], policy["call_seconds"]
        s = self.totals
        for attempt in range(2):
            if s["calls"] >= limits["calls"] or (role == "L3" and s["plan_calls"] >= self.plan_ceiling):
                raise Halt("model calls", "Exhausted")
            device = self.bank.allocate(self.guard, INFER, role)
            start = time.monotonic_ns()
            s["calls"] += 1
            s["plan_calls"] += int(role == "L3")
            seed = self.seed + s["calls"]-1
            row = dict(node=node, operation="generate", number=s["calls"], device=device.identity,
                       message=message, seed=seed, state="denied", call=self.guard.calls)
            try:
                count = self.model.count(message, min(self.remaining(), 4))
                # A pre-generation denial also needs its measured count on replay.
                row["count"] = count
                space = min(limits["context"]-count, limits["tokens"]-s["input_tokens"]
                            -s["output_tokens"]-count, limits["output"]-s["output_tokens"])
                if space < 16:
                    raise Halt("token budget", "Exhausted")
                limit = min(maximum, space)
                row["maximum"] = limit
                self.guard.check()
                response = device.run(message, limit, seed, min(self.remaining(), timeout))
                row.update(response=response, state="ok")
                s["input_tokens"] += response["input"]
                s["output_tokens"] += response["output"]
                require(response["input"] == count and 0 <= response["output"] <= limit
                        and type(response["text"]) is str, "meter mismatch")
                self.remaining()
                self.guard.check()
                return response["text"]
            except (OSError, HTTPException, ValueError) as exc:
                # Unknown use after a transport error is charged at the reserved ceiling.
                row.update(state="fault", fault=type(exc).__name__)
                s["input_tokens"] += row.get("count", 0)
                s["output_tokens"] += row.get("maximum", 0)
                if attempt or s["calls"] >= limits["calls"]:
                    raise Halt("equipment unavailable") from exc
                s["recoveries"] += 1
                self.log.send("control", role, role, "Recovery", node=node,
                              action="reconnect", failed=s["calls"])
            finally:
                elapsed = time.monotonic_ns()-start
                s["inference_ns"] += elapsed
                self.log.send("observation", "XRI", role, "Inference", elapsed_ns=elapsed, **row)

    def test(self, node, source, functions, final=False):
        actor, spec = ("QA", QA) if final else ("L1", TEST)
        if self.totals["tools"] >= LIMITS["tools"] or self.remaining() < 5:
            raise Halt("tool budget", "Exhausted")
        device = self.bank.allocate(self.guard, spec, actor)
        self.totals["tools"] += 1
        start = time.monotonic_ns()
        try:
            result = device.run(source, functions)
        except (OSError, subprocess.SubprocessError, ValueError):
            result = dict(verdict="Inconclusive", checked=0, errors=["test tool unavailable"])
        elapsed = time.monotonic_ns()-start
        self.totals["test_ns"] += elapsed
        self.log.send("observation", "XRI", actor, "Tested", node=node, device=device.identity,
                      elapsed_ns=elapsed, call=self.guard.calls, target=version(source),
                      cases=version(functions), result=result)
        self.remaining()
        self.guard.check()
        return result
