"""Post-seal E179 diagnostic. Expand unsupported notation without adding facts.

Interpret if as a conditional, max as binary maximum and / as exact rational
division in a mean equality. Never repair missing definitions or use the
acceptance set to choose a rewrite, solver, or witness.
"""
from pathlib import Path
import sys

from bench_playbook import cohort
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import alternate178, smt, smt_worker
from cpe.studio.lineage import Lineage
from studio_evidence import criteria, snapshot
from study_fidelity import coverage
from study_outcome import receipts
from study_workshop import ordered


def tree(words):
    """smt_worker.forms has already checked depth and balanced parentheses."""
    stack = [[]]
    for token in words:
        if token == "(":
            stack.append([])
        elif token == ")":
            child = stack.pop()
            stack[-1].append(child)
        else:
            stack[-1].append(token)
    return stack[0]


def rewrite(source, fields):
    rules = set()

    def render(term):
        if isinstance(term, str):
            return term
        match term:
            case ["if", test, yes, no]:
                rules.add("if")
                term = ["ite", test, yes, no]
            case ["max", left, right]:
                rules.add("max")
                a, b = render(left), render(right)
                text = f"(ite (>= {a} {b}) {a} {b})"
                if len(text) > smt.MAX_BYTES:
                    raise ValueError("expansion limit")
                return text
            case ["=", ["/", ["+", *terms] as total, divisor], rhs] if (
                    terms and divisor == str(len(terms))):
                rules.add("mean")
                term = ["=", total, ["*", divisor, rhs]]
        return "(" + " ".join(map(render, term)) + ")"

    lines = []
    for words in smt_worker.forms(source):
        if words[:1] == ["assert"]:
            lines.append(render(tree(words)))
        else:
            lines.append("(" + " ".join(words) + ")")
    if not rules:
        return None
    revised = "\n".join(lines)
    names, _ = smt_worker.constraints(revised)
    if names != dict.fromkeys(fields, "Int"):
        return None
    return "+".join(sorted(rules)), revised


def diagnose(evidence, fields, accepted):
    source, result = evidence["source"], evidence["result"]
    row = dict(formula=version(source), status=result["status"], rule=None, replay=None)
    try:
        change = rewrite(source, fields)
    except ValueError:
        # Incomplete syntax or a remaining contract violation. Do not guess.
        change = None
    if not change:
        row["issue"] = ("undeclared_or_unsupported_token" if result.get("reason") ==
                        "undeclared name or unsupported expression token" else "unsupported")
        return row
    row["rule"], revised = change
    answer = smt.run(revised)
    trace = {"default": answer["status"]}
    if answer["status"] == "unknown":
        answer = smt.run(revised, "simple")
        trace["simple"] = answer["status"]
    if answer["status"] in ("unknown", "unavailable"):
        answer = alternate178.run(revised)
        trace["alternate178"] = answer["status"]
    row["attempts"] = trace
    row["replay"] = coverage(fields, accepted, dict(source=revised, result=answer), extended=True)
    return row


def study(exam):
    root, source = Path("records/e179"), Path("examples/e179")
    results = decode(read(root/"results.json"))
    campaign = decode(read(root/"campaign.json"))
    modes = campaign["modes"]
    pin, orders = cohort(source, modes)
    require(pin == campaign["cohort"] and set(modes) == results["arms"].keys() ==
            results["archives"].keys(), "cohort drift")
    pins = criteria(source, orders)
    require(pins == results["criteria"], "criteria drift")
    tests = snapshot(exam, pins)
    rows = {}
    for mode in modes:
        require(digest(read(root/(mode+".zip"))) == results["archives"][mode] and
                results["arms"][mode].keys() == orders.keys(), "archive or order drift")
        for key, raw in orders.items():
            order, data, _ = receipts(root, mode, key)
            require(order == decode(raw), "changed order")
            if not data:
                continue
            graph = Lineage(**data["trial_graph"])
            graph.check()
            items = [n["value"] for n in ordered(graph) if n["kind"] == "formulation"]
            if not items or any(i["result"]["status"] != "invalid" for i in items):
                continue
            require(all(i["request"] == version(order) for i in items), "detached formula")
            accepted = decode(tests[key+".exam.json"])
            rows.setdefault(key, {})[mode] = [diagnose(i, order["fields"], accepted) for i in items]
    return dict(diagnostic_only=True, orders=rows)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
