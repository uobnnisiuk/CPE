"""Offline acceptance of E38 sealed software orders. No production or model imports."""
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT/"examples/e38"
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from grade_papers import digest, parse, read, require, sealed
from grade_e26 import GRADER, WORKER

require(digest(read(ROOT/"grade_e6.py")) == GRADER)
from grade_e6 import check, solution

Q40 = "ea70267590ce8a4f0a3bbfa6306e5880e2f69f38ddd81fd326639062a8ace652"


def pin(obj):
    return digest((json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2,
                              allow_nan=False)+"\n").encode())


def criteria(order, assurance, held, attachment):
    api = order["interface"]
    require(assurance.keys() == {"contract", "attachment", "policy"}
            and assurance["contract"] == "examples/1" and assurance["attachment"] == attachment
            and type(api["args"]) is list and len(api["args"]) == 1
            and type(api["fields"]) is dict and 3 <= len(api["fields"]) <= 4)
    sets = api["tests"], assurance["policy"], held
    require(all(type(rows) is list for rows in sets)
            and len(sets[0]) == 5 and len(sets[1]) == 12 and len(held) >= 32)
    inputs = set()
    for rows in sets:
        for case in rows:
            require(type(case) is dict and case.keys() == {"args", "expected"}
                    and type(case["args"]) is list and len(case["args"]) == 1)
            data, output = case["args"][0], case["expected"]
            require(type(data) is list and len(data) <= 32
                    and all(type(n) is int and abs(n) <= 1000 for n in data)
                    and type(output) is dict and output.keys() == api["fields"].keys()
                    and all(type(n) is int and abs(n) <= 10**12 for n in output.values())
                    and tuple(data) not in inputs)
            inputs.add(tuple(data))
    spec = api["spec"] + "\nReturn a dictionary with exactly these fields: " + json.dumps(
        api["fields"], ensure_ascii=False)
    return dict(name=api["name"], args=api["args"], spec=spec, uses=[], tests=sets[0]), sets


def validate(files, pins, meter, request, function, checks):
    def load(name):
        return parse(files[name+".json"])

    summary, g1, instance = load("summary"), load("g1"), load("instance")
    status = summary["status"]
    delivered = status == "Delivered"
    require(status in ("Delivered", "Blocked", "Exhausted") and summary["arm"] == "B"
            and summary["attachment"] == pins["order"] and summary["profile"] == Q40
            and pin(load("objective")["equipment"]) == Q40
            and meter.get("status", status) == status
            and type(meter["elapsed_ns"]) is int and meter["elapsed_ns"] > 0
            and meter["elapsed_ns"] >= summary["inference_ns"] + summary["test_ns"]
            and load("decision") == dict(summary=digest(files["summary.json"]),
                                         next="Continue" if delivered else "Review"))
    inputs = g1["inputs"]
    approval = dict(contract="examples/1", approval=pins["assurance"], count=17, checks=checks)
    require(all(inputs.get(k) == v for k, v in pins.items())
            and ("stock" in inputs) == ("stock" in pins)
            and g1["parent"] == digest(files["objective.json"]) and g1["request"] == request
            and g1["products"] == ["solution.py"] and pin(g1["functions"]) == pin([function])
            and g1["ac"] == ["signature", "output fields", "pure Python", "all public tests", approval])
    events = [parse(row) for row in files["events.jsonl"].splitlines()]
    writes = [(r["event"]+".json", r["details"]["sha256"]) for r in events
              if r["channel"] == "data" and r["to"] == "DB"]
    plugins, = [r["details"]["record"] for r in events if r["event"] == "PluginSet"]
    require(all(r["seq"] == i and r["run"] == "job" for i, r in enumerate(events, 1))
            and len(writes) == len(dict(writes))
            and dict(writes) == {n: digest(b) for n, b in files.items() if n.endswith(".json")}
            and instance["id"] == "job" and plugins["slots"]["harness"]["id"] == meter["route"])
    if "g2.json" in files:
        require(load("g2")["plugins"] == plugins and load("g2")["g1"] == digest(files["g1.json"])
                and instance["g2"] == digest(files["g2.json"]))
    else:
        require(instance["g2"] is None and "g3.json" not in files)
    require(all((name in files) == delivered for name in ("delivery.zip", "gate.json", "permit.json"))
            and "candidate.zip" not in files)
    dispatch = [e["details"] for e in events if e["event"] == "Delivered"]
    if "g3.json" in files:
        require(load("g3")["g2"] == digest(files["g2.json"]))
    if "evidence.json" in files:
        proof = load("evidence")
        require(proof["g1"] == digest(files["g1.json"]) and proof["g3"] == digest(files["g3.json"])
                and proof["target"] == pin(load("g3")["artifacts"])
                and proof["checks"] == checks and proof["inspector"] == WORKER)
    if not delivered:
        require(not dispatch and any(e["event"] == "interlock" for e in events))
        return status, None, None
    blob = files["delivery.zip"]
    product = digest(blob)
    code = solution(blob)
    expected = BytesIO()
    with ZipFile(expected, "w") as z:
        z.writestr(ZipInfo("solution.py"), code)
    proof = load("evidence")
    require(expected.getvalue() == blob and load("g3")["artifacts"] == {"solution.py": digest(code)}
            and instance["nodes"]["qa"] == "Accepted" and proof["package"] == product
            and pin(proof["result"]) == pin(dict(verdict="Pass", checked=17, errors=[]))
            and load("gate") == dict(evidence=digest(files["evidence.json"]),
                                     target=proof["target"], package=product)
            and load("permit") == dict(gate=digest(files["gate.json"]), package=product)
            and dispatch == [dict(package=product)])
    return status, code, product


def grade(root: Path, private: Path):
    """Report only suite verdicts. A refused or uninspectable job is never a success."""
    root, private = Path(root), Path(private)
    batch = read(PUBLIC/"manifest.json")
    cases = parse(batch)["orders"]
    require(type(cases) is list and cases)
    keys = [c["key"] for c in cases]
    require(all(re.fullmatch("[a-z][a-z0-9_-]{0,63}", k) for k in keys) and len(set(keys)) == len(keys))

    def snapshot(case):
        key = case["key"]
        room = root/key
        require(all(p.is_dir() and not p.is_symlink() for p in (room, room/"runs"))
                and {p.name for p in (room/"runs").iterdir()} == {"job"})
        meter = read(root/(key+".json"))
        route = parse(meter)["route"]
        require(route in ("whole", "menu", "compose") and not (room/"stock.json").is_symlink()
                and (room/"stock.json").exists() == (route == "compose"))
        source, qa, held = (read(folder/(key+".json")) for folder in (PUBLIC, PUBLIC/"checks", private))
        require(digest(source) == case["sha256"] and digest(qa) == case["assurance"]
                and digest(held) == case["grading"]
                and read(room/"input.json") == source and read(room/"assurance.json") == qa)
        pins = dict(order=case["sha256"], assurance=case["assurance"],
                    routing=digest(read(room/"route.json")), **{"generative/worker.py": WORKER})
        if route == "compose":
            pins["stock"] = digest(read(room/"stock.json"))
        manifest, files = sealed(room/"runs/job")
        require(manifest == parse(meter)["manifest"])
        return pins, meter, source, qa, held, files

    def inventory():
        require(all(p.is_dir() and not p.is_symlink() for p in (root, private, PUBLIC, PUBLIC/"checks"))
                and {p.name for p in root.iterdir()} == set(keys) | {k+".json" for k in keys}
                and read(PUBLIC/"manifest.json") == batch)

    inventory()
    # Use the E26 evaluator's exact isolated E9 worker, without importing production.
    blob = read(ROOT/"cpe/generative/worker.py")
    require(digest(blob) == WORKER)
    scores, bindings = {}, {}
    with TemporaryDirectory() as tmp:
        worker = Path(tmp)/"worker.py"
        worker.write_bytes(blob)
        for case in cases:
            key = case["key"]
            pins, raw, source, qa, held, files = snapshot(case)
            bindings[key] = pins, raw
            order, meter = parse(source), parse(raw)
            function, sets = criteria(order, parse(qa), parse(held), pins["order"])
            checks = pin([dict(function, tests=sets[0]+sets[1])])
            status, code, product = validate(files, pins, meter, order["request"], function, checks)
            verdicts = {k: check(worker, True, code, [dict(function, tests=rows)])[0]
                        for k, rows in zip(("public", "qa", "private"), sets, strict=True)}
            accepted = all(v == "Pass" for v in verdicts.values())
            scores[key] = dict(status=status, delivered=code is not None, accepted=accepted,
                               escape=code is not None and not accepted, product=product,
                               manifest=meter["manifest"], route=meter["route"], public_n=len(sets[0]),
                               qa_n=len(sets[1]), private_n=len(sets[2]), **verdicts)
    inventory()
    for case in cases:
        require(snapshot(case)[:2] == bindings[case["key"]])
    return scores


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python3 -I -B grade_e38.py ROOT PRIVATE OUTPUT")
    try:
        root, private, output = map(Path, sys.argv[1:])
        require(not output.is_symlink() and not output.exists() and
                all(not output.resolve().is_relative_to(p.resolve()) for p in (root, private, PUBLIC)))
        report = grade(root, private)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print("graded", len(report), "accepted", sum(v["accepted"] for v in report.values()))
    except Exception:
        sys.exit("grading failed, check frozen suites, sealed runs, worker and new output path")
