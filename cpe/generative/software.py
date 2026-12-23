"""Python adapter for the L1 quality loop. Only public contracts cross this boundary."""
from ..plant import require, version


def category(message):
    # Match inspector diagnostics, never interpret untrusted output as instructions.
    if message.startswith(("SyntaxError", "IndentationError", "TabError")):
        return "syntax"
    if message.startswith("ValueError direct dependencies"):
        return "dependency"
    if message.startswith(("ValueError forbidden", "ValueError indirect")):
        return "capability"
    return "interface"


def observe(result, functions, code):
    name = functions[-1]["name"]
    out = dict(node=name, target=version(code), contract=version(functions[-1]),
               checks={}, failures=[])
    checks, faults = out["checks"], out["failures"]
    verdict, count = result["verdict"], result["checked"]
    items = [(f["name"], i, test) for f in functions for i, test in enumerate(f["tests"])]
    require(verdict in ("Pass", "Fail") and type(count) is int and 0 <= count <= len(items),
            "invalid inspection")
    if not count:
        require(verdict == "Fail" and result["errors"], "missing static assessment")
        error = result["errors"][0]
        checks["structure"] = "Fail"
        faults.append(dict(id="structure", scope="local", kind=category(error),
                           actual=error[:180], strategy="contract"))
        return out
    checks["structure"] = "Pass"
    for owner, i, _ in items[:count]:
        checks[f"{owner}/{i}"] = "Pass"
    if verdict == "Pass":
        require(count == len(items) and not result["errors"], "partial pass")
        return out
    # E4's first-error response is also accepted for matched checkpoint experiments.
    errors = result.get("failures", [[count, result["errors"][0]]])
    require(errors and errors[0][1] == result["errors"][0], "missing failure")
    for index, detail in errors:
        require(type(index) is int and 1 <= index <= count, "case index")
        owner, i, test = items[index-1]
        key = f"{owner}/{i}"
        require(checks[key] == "Pass", "duplicate failure")
        checks[key] = "Fail"
        expected = test["expected"]
        if detail == owner+" modified input arguments":
            kind, strategy = "mutation", "preserve"
        elif " raised=" in detail:
            kind, strategy = "exception", "boundary"
        elif type(expected) is str:
            kind, strategy = "mismatch", "format"
        else:
            kind, strategy = "mismatch", "boundary"
        faults.append(dict(id=key, scope="local" if owner == name else "parent",
                           kind=kind, strategy=strategy, args=test["args"],
                           expected=expected, diagnostic=detail[:480]))
    return out


def revision(request, spec, prefix, observation, action, rules):
    """Start fresh. No rejected implementation, plan hint or unbounded conversation."""
    require(observation["contract"] == version(spec), "wrong contract")
    instructions = {
        "contract": ("The previous code violated the interface or allowed operations. "
                     "Use plain loops, comparisons and built-in data structures only. "
                     "No libraries, modules, imports, regex or extra definitions."),
        "format": ("Build the exact output string from the specified fields. Check lengths, "
                   "padding, separators and case against every example."),
        "preserve": "Use fresh data structures. Copy before changing anything. Leave every input intact.",
        "boundary": ("Derive a different algorithm from the specification. Check both sides of each "
                     "boundary, equality, order, rounding and empty inputs where relevant."),
    }
    sig = "def "+spec["name"]+"("+", ".join(spec["args"])+"):"
    lines = [rules, "Task: "+request, sig, spec["spec"], instructions[action]]
    if prefix:
        lines.extend(["Already defined. Do not redefine these functions:", prefix,
                      "Call these directly: "+", ".join(spec["uses"])])
    lines.append("Required examples (input -> correct return value):")
    for case in spec["tests"]:
        args = ", ".join(map(repr, case["args"]))
        lines.append(f'{spec["name"]}({args}) -> {case["expected"]!r}')
    failed = [x["id"] for x in observation["failures"]]
    if action == "contract":
        lines.append("Rejected check: "+observation["failures"][0]["kind"])
    else:
        lines.append("Recheck especially the examples with zero-based indices: " +
                     ", ".join(k.split("/")[-1] for k in failed[:4]))
    lines.append("Write a general solution. Check all examples mentally. Complete the function body only.")
    return dict(format="python", text="\n".join(lines), start=sig+"\n")


def differences(result, spec):
    """Limited public evidence only. Never infer acceptance from a cell score."""
    changes = []
    for cell in result.get("cells", []):
        index, field = cell["case"], cell["key"]
        require(type(index) is int and 1 <= index <= len(spec["tests"])
                and type(cell["pass"]) is bool, "unbound public observation")
        expected = spec["tests"][index-1]["expected"]
        require(field in expected and type(cell["actual"]) is str, "unknown field observation")
        if not cell["pass"]:
            changes.append(dict(example=index, field=field, expected=repr(expected[field])[:96],
                                actual=cell["actual"][:96]))
    return changes[:5] or result["errors"][:1]


def line_comments(code):
    """Recognize only a foreign trailing comment in an empty Python suite header.

    A slash pair after the suite colon cannot be an infix operator. Refuse
    continuations and possible multi-line strings. Do not remove executable
    statements or attempt to parse or execute code in this process.
    """
    import re
    if any(token in code for token in ("\\", "\r", "'''", '"""', ";", "#")):
        return code, "none"
    result = []
    changed = False
    for line in code.split("\n"):
        before, marker, after = line.partition("//")
        if (marker and re.fullmatch(r" +(?:(?:if|elif|while|for) [^:'\"]+|else): +", before)
                and re.fullmatch(r" +[A-Za-z][A-Za-z0-9 _()+*,:.=-]{1,119}", after)):
            line = before + "#" + after
            changed = True
        result.append(line)
    return "\n".join(result), "suite-comment" if changed else "none"
