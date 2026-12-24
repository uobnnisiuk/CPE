"""Optional post-release check of the E51 minutes product, separate from grading."""
from datetime import datetime, timedelta
import json
from pathlib import Path

from cpe.generative.equipment import inspect, passes


PRODUCT = Path(__file__).resolve().parent / "records/e51/products/recast/fix/runs/dispatch/module.py.txt"


def cases():
    yield dict(args=[[]], expected=0)
    yield dict(args=[["", " \t", "\n"]], expected=0)
    # Construct end clocks from known durations, discarding the date only when formatting.
    durations = (0, 1, 2, 29, 30, 59, 60, 61, 719, 720, 721, 1438, 1439)
    for hour in range(24):
        for minute in (0, 1, 29, 30, 58, 59):
            start = datetime(2000, 1, 1, hour, minute)
            rows = []
            for elapsed in durations:
                end = start + timedelta(minutes=elapsed)
                row = f"{start:%H:%M}-{end:%H:%M}"
                yield dict(args=[[row]], expected=elapsed)
                rows.append(row)
            # Mix cancellations, whitespace and duplicate shifts in totals exceeding a day.
            mixed = ["", *rows, " \t", rows[-1], f"\t{rows[-1]} \n"]
            yield dict(args=[mixed], expected=sum(durations) + 2 * durations[-1])


def main():
    tests = list(cases())
    functions = [dict(name="job_minutes", args=["rows"], uses=[], tests=tests)]
    result = inspect(PRODUCT.read_text(encoding="utf-8"), functions, external=True, observe=True)
    print(json.dumps(dict(verdict=result["verdict"], planned=len(tests),
                          checked=result["checked"], failed=len(result.get("failures", [])))))
    return 0 if passes(result, functions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
