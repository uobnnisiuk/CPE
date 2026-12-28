"""Research-only fallback with a different Z3 startup solver."""
from . import smt


def run(source: str) -> dict:
    """One isolated call on unchanged source, with the usual resource limits."""
    return smt._invoke(source, "warm-simple")
