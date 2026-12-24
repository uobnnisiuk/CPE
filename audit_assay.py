"""Post-release analysis only. No new generation or judgement on the production path."""
from pathlib import Path
import sys

from audit_transfer import action
from check_handoff import job
from cpe.plant import HERE, decode, digest, encode, read, require, version
from cpe.studio import assay, instruments, lab, methods
from study_freedom import summarize


def compare(key, candidate, reference):
    order, calls, material = job(candidate, "workshop", key)
    bank = decode(read(HERE/methods.SLOT))
    require(version(bank) == methods.APPROVED, "method drift")
    a, b = (Path("examples", era) for era in (candidate,reference))
    require(read(a/(key+".json")) == read(b/(key+".json")), "order drift")
    criterion = key+".exam.md"
    require(decode(read(a/"criteria.json"))[criterion] == decode(read(b/"criteria.json"))[criterion],
            "changed criterion")
    runs = {**summarize(Path("records",reference))["orders"][key],
            **summarize(Path("records",candidate))["orders"][key]}
    results = {}
    def fingerprint(call):
        return [call["node"],call["message"],call["seed"],call.get("maximum"),
                call.get("response",{}).get("text")]
    for mode, trial in runs.items():
        require(trial["limits"] == runs["wide"]["limits"], "ceiling")
        control = job(candidate if mode == "workshop" else reference, mode, key)[1]
        prefix = 0
        for left,right in zip(calls,control):
            if fingerprint(left) != fingerprint(right):
                break
            prefix += 1
        results[mode] = dict(common_with_workshop=prefix, first=trial["first"],
                             delivered=trial["delivered"], calls=trial["used"]["calls"],
                             wall_ns=trial["resources"]["wall_ns"], tokens=trial["used"]["tokens"])
    if not material:
        return dict(results=results, branch="incomplete")
    ws = material["workspace"]
    plan = ws["decisions"][0]
    require(plan["memory"] == methods.recall(bank,order,plan["state"]), "scope")
    if plan["method"] != "assay":
        return dict(results=results, branch="not triggered", plan=action(plan), signal=plan["state"])
    require(assay.eligible(plan["state"],plan["memory"]["scores"],plan["left"],plan["planning"]),
            "incorrect change")
    at = runs["workshop"]["limits"]["calls"] - plan["left"]["calls"]
    source = plan["trials"]
    require(1 <= len(source) <= 2 and calls[at]["node"]=="instrument", "branch")
    checks = []
    for i,row in enumerate(source):
        raw = calls[at+i]["response"]["text"].rstrip()
        if not row["program"]:
            require(row["values"] is None and (not raw or "<|" in raw or "\x00" in raw
                    or len(assay.HEADER+raw)>3200), "envelope")
            checks.append(dict(unavailable=True))
            continue
        program = row["program"]
        require(assay.HEADER+raw == program, "changed method")
        result = lab.operate(order, "experiment", program, "", {}, "")
        require(version(result)==row["result"], "measurement replay")
        point = next(f for f in ws["findings"] if f["method"]==row["method"] and f["raw"]==row["result"])
        require(point["target"] == version(order) and point["input"] == program and
                point["claim"]=="unverified", "record")
        if row["values"] is not None:
            require(assay.readings(result)==row["values"], "reading replay")
        diagnostic = None
        if program.endswith("\ntrial()") and row["values"] is None:
            # Post-grade measurement only. The same restricted equipment checks
            # the entire remaining definition. No extra result goes to a writer.
            revised = program.removesuffix("\ntrial()").rstrip()
            probe = lab.operate(order, "experiment", revised, "", {}, "")
            diagnostic = dict(program=version(revised), report=probe, values=assay.readings(probe))
        # A positive match here is a warning. Absence does not establish dependence.
        literal = row["values"] is not None and program.splitlines()[-1].strip() == "return "+repr(row["values"])
        checks.append(dict(program=version(program), result=version(result), observed=row["values"],
                           ends_with_return_of_exact_output_literal=literal,
                           offline_without_final_call=diagnostic))
    final = source[-1]
    path = [c["node"] for c in calls[at:at+3]]
    require(path[1]==("interpret" if source[0]["values"] is not None else "remodel")
            and path[2]=="draft", "feedback path")
    prompt = calls[at+2]["message"]["text"]
    if final["values"] is not None:
        require(final["program"] in prompt and "Observed list: "+instruments.compact(final["values"]) in prompt,
                "disconnected writer")
    else:
        require("Both experiments were inconclusive" in prompt, "unjustified measurement")
    return dict(results=results, branch=path, observations=checks, origin=plan["memory"]["scores"])


def audit():
    new = read(Path("examples/e58/estimate.json"))
    old = new.replace(b'"work_order.md":', b'"work-order.md":').replace(b'"rack_count.md":', b'"rack-count.md":')
    require(digest(old) == "3414a37a4ca87b1f12a81d71f8a3d43af2c956cc4cd6707ab061a4533889ca35", "intake")
    return dict(intake=dict(before=digest(old), after=digest(new)),
                known=compare("study","e58x","e57"), unseen=compare("estimate","e58","e58"))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(audit()))
