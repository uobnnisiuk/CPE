"""L1 observations about an explicit SMT-LIB constraint set."""
from pathlib import Path
import subprocess
import sys

from ..plant import Halt, decode
from ..resources import Device, Need

MAX_BYTES = 32768


def run(source: str, engine="default") -> dict:
    """Return one model and, when available, a different satisfying assignment.

    Supply declare-const (Int or Bool) and assert commands using linear integer
    arithmetic, comparisons, distinct, ite and Boolean connectives. Comments,
    a leading (set-logic QF_LIA), and trailing check-sat/get-model are optional.
    One isolated child performs up to two solver checks on this input.

    Uniqueness concerns all declared constants together. A solver result says
    nothing about whether the assertions faithfully represent an external task.
    """
    if engine not in ("default", "simple"):
        return dict(status="invalid", executions=0, reason="solver mode")
    return _invoke(source, engine)


def _invoke(source, engine):
    """Shared isolated launch. Internal strategy names are fixed by the caller."""
    try:
        if (type(source) is not str or len(source) > MAX_BYTES or not source.strip()
                or "<|" in source or "\x00" in source):
            raise ValueError
        payload = source.encode()
        if len(payload) > MAX_BYTES:
            raise ValueError
    except ValueError:
        return dict(status="invalid", executions=0, reason="invalid or oversized SMT-LIB source")

    try:
        worker = Path(__file__).resolve().with_name("smt_worker.py")
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", worker, engine], input=payload,
                              cwd="/", env={}, close_fds=True, timeout=3, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if len(proc.stdout) > MAX_BYTES or b"<|" in proc.stdout:
            raise ValueError
        result = decode(proc.stdout)
        if type(result) is dict and result.get("status") in ("sat", "unsat", "unknown", "invalid"):
            return result
    except (Halt, OSError, ValueError, RecursionError, subprocess.SubprocessError):
        pass
    return dict(status="unavailable", reason="Z3, isolation or resource limit")


DEVICE = Device("z3-qf-lia/2", Need("solve", "smt", "smtlib/1", "model/1", "production"),
                frozenset({"L1"}), run)
