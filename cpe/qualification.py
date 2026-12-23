"""Offline QA of a portable field. Never select, publish or dispatch an asset here."""
import subprocess

from .generative import clarify, dataflow, equipment, planning
from .plant import Halt, digest, read, require, version


def _cases(api, checks, field):
    # Only the original public contract goes through the production intake.
    planning.intake(dict(request="qualify", interface=api), "qualify")
    require(len(api["args"]) == 1 and len(api["tests"]) == 5 and
            type(checks) is list and len(checks) == 12 and
            type(field) is str and field in api["fields"], "qualification scope")
    dataflow.domain(api)
    tests, seen = [], set()
    for row in api["tests"] + checks:
        require(type(row) is dict and row.keys() == {"args", "expected"}
                and type(row["args"]) is list and len(row["args"]) == 1
                and type(row["expected"]) is dict and row["expected"].keys() == api["fields"].keys()
                and all(type(v) is int for v in row["expected"].values()), "qualification row")
        series, = row["args"]
        require(type(series) is list and len(series) <= 32
                and all(type(n) is int and abs(n) <= 1000 for n in series)
                and tuple(series) not in seen, "qualification input")
        seen.add(tuple(series))
        tests.append(dict(args=[series.copy()], expected=dict(projection=row["expected"][field])))
    return tests


def inspect_term(term, api, checks, field):
    """Require agreement of the interpreter, isolated compiler output and 17 owner cases.

    The two execution paths share a parser. Neither receives another field's code.
    The interpreter receives inputs only. Evidence carries digests, never diagnostics.
    """
    try:
        tests = _cases(api, checks, field)
        port = dict(name="inspect_projection", args=["series"], tests=[])
        plan = dataflow.projection(port, term)
        # clarify.vector supports the zero literal and vector abs only.
        for node in plan["nodes"].values():
            require(all(key in plan["nodes"] or key in ("series", "0") for key in node["args"])
                    and not (node["op"] == "abs" and node["types"] == "s"),
                    "outside qualification interpreter")
        values = [clarify.vector(term, port, test["args"]) for test in tests]
        require(all(type(n) is int and n == t["expected"]["projection"]
                    for n, t in zip(values, tests, strict=True)), "qualification disagreement")

        lines = {k: dataflow.lower(plan["nodes"][k]) for k in plan["schedule"]}
        source = dataflow.assemble(port, plan["outputs"], lines)
        functions = [dict(port, uses=[], tests=tests)]
        worker = digest(read(equipment.WORKER))
        result = equipment.inspect(source, functions)
        require(digest(read(equipment.WORKER)) == worker and equipment.passes(result, functions),
                "qualification sandbox denied")
        return dict(contract="projection-qa/1", field=field, term=version(term),
                    api=version(api), checks=version(checks), plan=version(plan),
                    source=version(source), worker=worker, signature=version(values),
                    public=5, supplementary=12, checked=17, verdict="Pass")
    except (TypeError, ValueError, AttributeError, LookupError, RecursionError,
            OverflowError, OSError, subprocess.SubprocessError):
        raise Halt("qualification unavailable") from None
